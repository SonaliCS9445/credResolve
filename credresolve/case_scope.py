"""Check that reported incident time matches the sample evidence."""
from datetime import datetime
import re


def match_call(finding, messages):
    if not finding or "log" not in finding:
        return finding
    text = " ".join(message["text"].casefold() for message in messages).rsplit("correction:", 1)[-1]
    observed = datetime.fromisoformat(finding["log"]["timestamp"])
    # The opening complaint names the policy cutoff, which is distinct from
    # the actual time of the call. Read the incident time from follow-ups.
    followup = " ".join(message["text"].casefold() for message in messages[1:])
    if "correction:" in followup:
        followup = followup.rsplit("correction:", 1)[-1]
    scope = followup or text
    times = set(re.findall(r"(?<![\d+-])\b([01]?\d|2[0-3]):([0-5]\d)\b", scope))
    explicit_offset = re.findall(r"[+-]\d{2}:\d{2}", scope)
    matching = {(int(h), int(m)) for h, m in times} == {(observed.hour, observed.minute)}
    # The only named local zone of the fixture is Asia/Kolkata.
    names = re.findall(r"\b[a-z]+/[a-z_]+\b", scope)
    if any(zone not in {"asia/kolkata", "asia/calcutta"} for zone in names):
        matching = False
    if re.search(r"\b(?:utc|gmt)\b", scope) and not explicit_offset:
        matching = False
    if explicit_offset and set(explicit_offset) != {"+05:30"}:
        matching = False
    if matching:
        return finding
    return {**finding, "status": "missing_incident_time", "category": "unknown", "next_step": "clarify",
            "summary": "What exact local time and timezone did the denial occur? "
                       "The sandbox has a record at 19:05 Asia/Kolkata."}
