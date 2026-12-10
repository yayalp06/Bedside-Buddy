# Course notes and resources

## Data validation and provenance

Check unique identifiers and valid domains before loading a database. Keep source codes such as `none_reported` distinct from blank fields. Document field meaning and uncertainty in a data dictionary so downstream logic does not infer permissions from an unrelated flag. Separate imported examples from records created during the demo.

## Role-based access and consent

In Bedside Buddy, the server checks identity, role, and staff assignment on each protected action. The interface reflects those checks. A patient invitation and an assigned staff approval are separate events. A permission revision lets the server reject a review submitted against stale consent.

## Knowledge retrieval and human confirmation

A small local full-text search index gives the companion a reproducible reference library. It can return a draft request, which the user can review before anything enters the staff queue. Optional speech is an input or output method. It does not change the approval flow.

## Verification

Test the expected request flow and the boundaries. A patient cannot act as staff, an unassigned staff account cannot open the record, and family access ends after withdrawal. Trace test outcomes to the exact build and note where transport, browser, provider, or device tests differ.

## References

- [Python sqlite3 documentation](https://docs.python.org/3/library/sqlite3.html) for database connections and transactions.
- [SQLite FTS5](https://www.sqlite.org/fts5.html) for the starter knowledge index.
- [MDN Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API) for browser narration.
- [Vosk offline speech recognition](https://alphacephei.com/vosk/) for optional local dictation.
- [GitHub Codespaces port forwarding](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace) for private remote demo previews.
