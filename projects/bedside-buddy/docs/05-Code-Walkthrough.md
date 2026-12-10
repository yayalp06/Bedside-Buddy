# Bedside Buddy code walkthrough

## Read through the app in workflow order

| Order | File | What to review |
| --- | --- | --- |
| 1 | [web/index.html](../app/web/index.html) | Sign-in form, workspace, Buddy illustration, and script entry points |
| 2 | [web/app.js](../app/web/app.js) | `api()`, `refresh()`, `patient()`, `staff()`, and `family()` wire user actions to the role-specific dashboards. |
| 3 | [server.py](../app/server.py) | `Handler.do_GET()` serves assets. `Handler.do_POST()` checks origin and session and dispatches JSON actions. `initialize()` seeds the demo. |
| 4 | [backend.py](../app/backend.py) | `_auth()`, `request()`, `acknowledge()`, `family_permission()`, and `review_family()` apply role and assignment rules. |
| 5 | [schema.sql](../app/schema.sql) | Requests, staff assignments, permission revisions, communications, and audit records persist here. |
| 6 | [companion.py](../app/companion.py) | `Knowledge` reads the local full-text index. `Companion` selects local or opted-in cloud replies and can return a draft. |
| 7 | [speech.py](../app/speech.py), [web/dictation.js](../app/web/dictation.js), and [web/navigation.js](../app/web/navigation.js) | Optional transcription creates an editable draft. Navigation answers and submission use separate paths. |
| 8 | [tests/](../app/tests/) | Tests cover persistence, sessions, request and consent boundaries, local knowledge, speech, and CLI startup. |

## Trace a water request

A patient sends a chat message. The `/api/chat` result can contain `draft_request`. The browser displays the draft and waits for confirmation. The confirm button calls `/api/request`. The backend inserts the record under the signed-in patient and logs an audit event. The staff action calls `/api/acknowledge` with a request ID, note, and resolution flag. The backend checks staff assignment before updating the request. The patient sees the updated status on refresh.

## Trace a family invitation

The patient calls `/api/permission` to create a pending invitation. The staff dashboard includes the current permission revision. `/api/family-review` checks the assigned staff member, the active consent, and that revision. A subsequent family read exposes the approved connection and intentionally shared content. Withdrawal changes the permission and blocks later family requests. The approved family view has separate channels for mood check-ins, meal notes, care updates, and messages with the patient and assigned staff. Patients and assigned staff can share meal notes. Family can read those notes and send messages through either conversation. Assigned staff can read both complete message threads for the current approval period, with replies kept in the staff thread. The schema upgrade preserves existing messages and adds the meal channel.

## Trace the data and verification

The [synthetic CSV and content files](../app/sources/) seed the demo database. [Starter knowledge](../app/knowledge/starter.json) feeds a separate search index. [Startup tests](../app/tests/test_startup.py) check that a short password leaves no database and that an existing database survives another initialization attempt.
