# Ticket ownership demo

The Tickets board now supports updates. This replaces the earlier read-only board.

1. Create a product case as Sam. Sign in as Reviewer to resolve conflicts and approve the PRD. Sign back in as Sam to assign both tickets to Lee with a reason.
2. Sign out and sign in as Lee. Start the pilot, report a blocker and open Follow-ups. Both Sam and Lee see the blocker. Resume and submit delivery evidence.
3. Switch to Sam. Compare the evidence with the acceptance criteria. Confirm the outcome or reopen the pilot with a reason.
4. The measurement task can start after pilot delivery. Confirm both tasks to close the case. Reopening the pilot also reopens dependent measurements for a fresh check.
5. Open the case activity history to see who changed each ticket and why. Use ticket notes for progress updates. New case messages pause the approved batch until another approval. Prior revisions remain in history.

## Design decisions

The original requester assigns and verifies work. Only the owner can start, block or deliver it. API actions require a signed-in session. See ACCESS.md for the account setup and local demo limits.

GET /tickets returns the latest approved batch per case. POST /cases/{case_id}/tickets/{ticket_id} takes actor, version, operation and note. Assign also requires owner. Valid operations are assign, start, block, deliver, accept and reopen. Every write checks the current case version.

GET /follow-ups?actor=Sam derives reminders from case events. Assignments needed, blockers, deliveries and reopened work receive immediate attention. Other reminders become overdue after 24 hours. The dashboard checks every minute. No background email or external messages are sent. Reading the same reminders does not create events. Replaying all cases is acceptable for this demo but should move to indexed projections at larger scale.

Run the ownership tests with the project Python environment using python -m unittest test_ownership. The optional browser_check.py exercises the board with a temporary database.
