# Local accounts and access

This guide supersedes earlier demo identity and requester approval instructions.
Open http://127.0.0.1:8001/ for the local model or http://127.0.0.1:8000/ for offline rules.
Set three distinct passwords, each 12 to 128 characters, on the first visit.
Keep them in a password manager. There is no built-in password recovery.
Sign out before changing users. Both ports share the database and browser cookie.

| User | Role | Responsibilities |
| --- | --- | --- |
| Sam | Requester | Create cases, assign tickets, accept deliveries and reopen work |
| Reviewer | Approver | Make manual decisions, resolve conflicts and approve PRDs |
| Lee | Engineer | Start, block and deliver assigned tickets |

All three can read the shared workspace and contribute context. A new message can pause approved work. Use ticket notes for delivery updates. The review inbox now belongs to Reviewer. API examples that specify actor must match the signed-in name. Use Reviewer for approval and conflict resolution.

## Design and limits

The local app uses a one-time loopback setup, scrypt password verifiers and eight-hour server sessions. Setup is available to the first local visitor before initialization. Use only on a trusted development computer with synthetic data. Keep both servers on loopback. There is no tenant isolation, login throttling, public deployment configuration or migration for old cases owned by arbitrary demo names. Create a new case as Sam if a legacy requester cannot sign in.

These choices follow the [OWASP password storage guide](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [session management guide](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). The demo uses HTTP locally. A public deployment needs HTTPS and an established identity provider.

Run browser_check.py for a temporary first-run setup and multi-role demo. The test creates its own random passwords in memory and never configures your workspace.
