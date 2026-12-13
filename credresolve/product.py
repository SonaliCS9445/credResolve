"""Build reviewable product revisions from attributed case messages."""
import re

MEASURE = r"\d+(?:\.\d+)?\s*(?:%|minutes?|seconds?|hours?|days?)"
TARGET = re.compile(r"(?:target(?: is| of)?[ :]+|(?:reduce|increase|cut).*?\bto\s+)(" + MEASURE + ")", re.I)
RULE = re.compile(r"\b(?:must|should)\s+(not\s+)?([^.!?;\n]+)", re.I)


def draft(events, choice=None):
    previous = [e["prd"] for e in events if e["kind"] == "prd"]
    prior = previous[-1] if previous else {}
    messages = [dict(version=e["version"], actor=e["actor"], text=e["text"])
                for e in events if e["kind"] == "message"]
    fields = {}
    problem = None
    users = set()

    def record(key, value, source):
        fields.setdefault(key, {}).setdefault(value, []).append(source["version"])

    for msg in messages:
        text = msg["text"].lower()
        users.update(re.findall(r"\b(?:agents?|managers?|customers?|users?|teams?)\b", text))
        if not problem and re.search(r"manual|takes|spend|delay|bottleneck|struggle", text):
            problem = msg["text"]
        for match in TARGET.finditer(text):
            record("target", match[1].strip(), msg)
        measured = re.search(MEASURE, TARGET.sub("", text))
        if measured:
            record("baseline", measured[0], msg)
        for match in RULE.finditer(text):
            record("rule: " + " ".join(match[2].split()), "forbid" if match[1] else "require", msg)

    decisions = list(prior.get("decisions", []))
    if choice:
        decisions.append(choice)
    conflicts, agreed = {}, {}
    for key, options in fields.items():
        if len(options) == 1:
            agreed[key] = next(iter(options))
            continue
        selected = next((d for d in reversed(decisions) if d["field"] == key), None)
        if selected and selected["options"] == options:
            agreed[key] = selected["value"]
        else:
            conflicts[key] = options

    baseline, target = agreed.get("baseline"), agreed.get("target")
    questions = []
    for key, value in (("problem", problem), ("users", users), ("baseline", baseline), ("target", target)):
        if not value and key not in conflicts:
            questions.append("Please specify the " + key + " for this workflow.")
    if baseline and target:
        unit = lambda value: re.sub(r"[\d.\s]", "", value).rstrip("s")
        if unit(baseline) != unit(target):
            questions.append("Confirm a baseline and target in the same unit.")

    notes = any(re.search(r"\bnotes?\b", m["text"], re.I) for m in messages)
    review_forbidden = agreed.get("rule: review drafts") == "forbid"
    proposal = ("Provide an editable note draft with a manual entry fallback." if notes else
                "Pilot a guided workflow for the reported bottleneck.")
    criteria = ["Users can complete the workflow manually when assistance is unavailable.",
                "A user can review and change suggested content before saving." if notes else
                "The pilot records completion and abandonment separately."]
    if notes and review_forbidden:
        proposal = "Pilot a structured manual note template without generated drafts."
        criteria[1] = "Users can save a completed template without reviewing a generated draft."
    for key, value in agreed.items():
        if key.startswith("rule: "):
            modal = "must" if value == "require" else "must not"
            criteria.append(f"Users {modal} {key[6:]}.")
    if baseline and target:
        criteria.append(f"Compare the same workflow for the same user group against {baseline}. "
                        f"Report whether the pilot reached {target}.")
    return dict(revision=len(previous) + 1, request=messages[0]["text"], problem=problem,
                users=sorted(users), sources=messages, decisions=decisions, conflicts=conflicts,
                open_questions=questions, baseline=baseline, target=target,
                proposed_solution=proposal, acceptance_criteria=criteria,
                alternatives=["Pilot a reusable template without AI.", "Simplify the manual process."],
                dependencies_to_verify=["Existing workflow capabilities", "Access to baseline and pilot metrics"],
                edge_cases=["Missing input", "Interrupted sessions", "Assistance unavailable"])


def tickets(case_id, prd):
    revision = prd["revision"]
    tasks = [("Implement pilot", prd["proposed_solution"], prd["acceptance_criteria"][:-1]),
             ("Measure pilot outcome", prd["problem"], prd["acceptance_criteria"][-1:])]
    return [dict(id=f"{case_id}-{revision}-{i}", revision=revision, status="open",
                 title=title, description=description, acceptance_criteria=criteria)
            for i, (title, description, criteria) in enumerate(tasks, 1)]
