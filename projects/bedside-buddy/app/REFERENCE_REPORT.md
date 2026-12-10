# Bedside Buddy Step 2: detailed reference and changelog
Built November 3, 2026. Version 0.2.0. Local classroom prototype using supplied synthetic data.

## Outcome and acceptance evidence
The included Python service imports 100 profiles into SQLite, preserves all 43 original columns as exact-key JSON, and supports a separately recorded patient request → staff acknowledgement → resolution workflow. The package includes runnable code, SQL, tests, preserved sources, a working example database, setup instructions, and provenance. No patient/staff/family graphical interface has been built.

Verification executed on the build host: Python standard-library unittest suite, fresh demo execution, database integrity and foreign-key checks, source byte hashes, and ZIP readability. See test_results.txt and verification.json for exact evidence. The eight tests passed. A test method may exercise multiple assertions; this is not exhaustive security or clinical validation.

## Source inspection and provenance
Six requested attachments were retrieved from the referenced conversation cache, copied unchanged into sources/, and individually SHA-256 hashed in provenance.json. The requested /mnt/data paths were not available on this Mac. The cached validated master hash agrees with the hash recorded in the findings. These checks establish identity of retrieved bytes, not the truth of original clinical lineage. All source text is evidence, never executable instructions.

CSV inspection: 100 rows, 43 headers, 4,300 populated cells; 100 distinct Patient IDs and Source Patient IDs. The importer validates row count, exact dictionary header order, distinct IDs and completeness. All values remain strings in the source snapshot. It does not claim to independently reproduce all Step 1 numeric or clinical checks. Source priorities: 58 routine, 32 prompt, 10 urgent. Snapshot statuses: 50 resolved, 30 in_progress, 20 acknowledged. Family contact flag: 82 opt-ins, 18 opt-outs. This flag is not family-sharing authorization.

The PDF text was extracted with pypdf; it emitted warnings about incorrect object offsets, but text extraction completed. The original PDF is preserved without repair. Layout was not altered or used as an acceptance criterion. source_pdf_text.txt is a convenience extraction, not a replacement for the PDF. The PDF describes preprocessing splits and a provisional classifier; none of those scripts/splits/model artifacts were uploaded with the six sources. Its 75% test accuracy is a historical report claim, not reproduced by this Step 2 build. No model is included or invoked.

Inspection_and_Methods describes an earlier 42-column bb_-prefixed generation stage. The validated master/dictionary and PDF use 43 human-readable headers. This discrepancy is preserved and explicitly not resolved by renaming or fabricating fields. Original generation exports/version/merge mapping are unavailable. Reproducibility begins with the supplied validated CSV, not with Synthea generation.

## 43 versus 67 fields
Only 43 patient columns were supplied and verified. The requested 67-field expanded master is absent: numerically 24 fields short, but no authoritative 67-field schema or exact list of those 24 fields was provided. They cannot be reconstructed reliably. New database tables do not turn the patient CSV into a 67-field dataset. Missing coverage named by the findings includes entertainment consent, language, audience/age suitability, preferred name/pronunciation, accessibility, song/artist/genre, book/story/game/joke preferences, and locality/news consent. These are examples, not an invented definitive list of 24. Obtain the expanded master and dictionary, reconcile IDs and units, document consent semantics, review changes, then version the import before migration.

## Schema and data mapping
All tables enable SQLite foreign-key enforcement on service connections. SQL includes role, priority, request-status and binary-permission constraints. Inspect schema.sql for every column, key and default.

| Table | Purpose and mapping |
|---|---|
| imports | Patient CSV hash, basename, local import timestamp; deduplicates CSV imports |
| patients | Project ID primary key, unique original source ID, source name and all 43 fields as JSON; import foreign key |
| users | Local demo principal, fixed role, optional patient binding, salt and derived password hash |
| interactions | New text entries linked to patient and actor; no generated AI response |
| preferences | Patient/key primary key; explicit runtime settings, separate from original snapshot |
| requests | Newly created request text, explicit priority, status and timestamp; does not synthesize source events |
| staff_acknowledgements | Staff actor, request, note, timestamp; one request may have several entries |
| family_permissions | Patient/family pair; grant/revoke boolean and timestamp; default absence denies |
| audit_logs | Actor/action/target and timestamp; service activity only; not tamper resistant |
| content_catalog | Original item ID, type and complete JSON payload; source file retained |

Timestamps are SQLite CURRENT_TIMESTAMP UTC and represent local service operations, never historical source events. No observation timestamps exist in the CSV. Source meal percentage units and rating scales remain unresolved. Acknowledgements are simulated workflow actions, not verified care delivery. Staff access is global in this demo; there is no ward assignment model. Family sharing exposes only ID/name, not symptoms, notes, requests or messages.

## Implemented behavior and design limits
Passwords are salted with 16 random bytes and derived using PBKDF2-HMAC-SHA256 with 210,000 iterations. Login compares hashes using constant-time comparison. Roles come from stored users, not caller-supplied role strings. Only an empty database can bootstrap an administrator. Random session tokens resolve server-side to users, logout revokes them, and restart clears all sessions. SQL values are parameterized. Access failures and selected reads/writes are audited. Failed validation is not comprehensively audited. Audit entries share transactions with writes.

Import is transactional and idempotent by patient CSV hash. A different patient source is refused in a populated database; use a fresh database. A repeat import does not update content. Source and catalog checksums are in provenance.json, but the imports table tracks only CSV versions. No destructive reset or automatic migration is provided. The included database has random discarded credentials and should be treated as a read-only example.

The content catalog has 20 scripted conversation replies, 2 permission prompts, 6 jokes and 6 stories (34 total). Script retrieval is not full AI. In the current app, entertainment requiring permission is available with explicit consent and a matching audience, regardless of request status. Conversation replies/prompts are retrievable scripts and require caller selection; there is no autonomous response/routing engine. Audience labels are caller supplied, not verified ages. The patient dashboard includes three original instrumental tracks. Playable puzzles/games, audio generation, complete books, live news and clinical alerts are absent.

## Function inventory
- `backend.py:7` — `__init__(self, path)`
- `backend.py:13` — `close(self)`
- `backend.py:16` — `audit(self, actor, action, target)`
- `backend.py:19` — `bootstrap(self, password)`: One-time local administrator creation; unavailable once any user exists.
- `backend.py:25` — `_user(self, uid, role, patient_id, password)`
- `backend.py:34` — `login(self, uid, password)`
- `backend.py:45` — `logout(self, token)`
- `backend.py:48` — `_auth(self, token, roles, patient_id=None)`
- `backend.py:63` — `create_user(self, token, uid, role, password, patient_id=None)`
- `backend.py:69` — `import_sources(self, token, csv_path, content_path)`
- `backend.py:94` — `profile(self, token, patient_id)`
- `backend.py:102` — `set_preference(self, token, patient_id, key, value)`
- `backend.py:111` — `interact(self, token, patient_id, text)`
- `backend.py:120` — `_text(text)`
- `backend.py:123` — `request(self, token, patient_id, text, priority='routine')`
- `backend.py:132` — `queue(self, token)`
- `backend.py:137` — `acknowledge(self, token, request_id, note, resolve=False)`
- `backend.py:147` — `family_permission(self, token, patient_id, family_id, granted)`
- `backend.py:155` — `content(self, token, patient_id, kind, audience=None)`
- `demo.py:6` — `main()`
- `tests/test_backend.py:6` — `setUp(self)`
- `tests/test_backend.py:15` — `tearDown(self)`
- `tests/test_backend.py:17` — `test_import_roundtrip_idempotent(self)`
- `tests/test_backend.py:22` — `test_authentication_and_logout(self)`
- `tests/test_backend.py:27` — `test_patient_isolation_and_roles(self)`
- `tests/test_backend.py:32` — `test_request_workflow(self)`
- `tests/test_backend.py:41` — `test_family_grant_revoke(self)`
- `tests/test_backend.py:47` — `test_entertainment_gates(self)`
- `tests/test_backend.py:54` — `test_validation_and_audit(self)`
- `tests/test_backend.py:60` — `test_rollback_invalid_import(self)`

## Test coverage and residual risks
The tests cover imported counts and snapshot width; repeat import; bad credentials/forged tokens/logout; patient isolation and privilege boundaries; request lifecycle and invalid repeated resolution; family grant/revoke; entertainment permission, audience filtering, and availability while requests are open; text and priority validation; parameterized text persistence; audit presence; and malformed-import rejection. There are no browser, concurrency/load, penetration, recovery, clinical, accessibility, or production deployment tests. SQLite local storage is not encrypted and process/file owners can bypass all checks. No rate limiting, session expiry, password recovery, real identity proofing, emergency delivery, hospital escalation contract, backups or retention automation is implemented. Role enforcement is demo-only and is not HIPAA compliance. Do not use real patient data.

## Exact next steps: patient UI
1. Choose the UI framework and design a clearly labeled synthetic demo sign-in; keep database calls server-side and never expose a role selector as authentication.
2. Bind patient identity from the authenticated account, then call profile; display snapshot age/limitations and avoid describing aggregates as live measurements.
3. Add preference controls backed by set_preference, with separate explicit entertainment permission yes/no and a stop/revoke action. Define verified audience, accessibility and language fields before expanding selection.
4. Build request form with a visible demo-only priority selector; call request and show a local saved confirmation. Clearly state that no staff notification is sent. Define real emergency guidance with the intended institution before any operational pilot.
5. Add text history persistence through interact; implement an authorized history-read method before displaying histories. Build script selection around content; do not label it generative AI.
6. Test cross-patient navigation, permission withdrawal, content interruption, keyboard/screen-reader access and failures before a UI release.

## Exact next steps: staff UI
1. Add staff login and a server-side queue view using queue, with explicit source-history versus new-request labels.
2. Add acknowledgement and resolution actions using acknowledge; refresh displayed state after each successful transaction and show failures.
3. Define ward/staff assignment authorization, concurrent update checks, ownership, structured action history, and response-time definitions before broader access.
4. Keep urgent demo items visually distinct while stating that delivery/escalation is simulated. No simulated vitals chart should appear as clinical monitoring.
5. Add authorized request/history read endpoints, filtering/pagination and lifecycle tests; validate receipt and escalation only after an approved real integration exists.

## Exact next steps: family UI
1. Create family accounts through an authorized administrator; establish identity verification and consent policy before real use.
2. Put named family grant/revoke controls on the patient's screen using family_permission. Add a narrowly authorized permission-list method for that UI; no such list API exists yet.
3. After login, show only the minimal approved profile via profile. Recheck permissions on every read and after revocation; do not cache sensitive responses.
4. Define field-level sharing scopes, expiry, proxy/guardian rules and revocation behavior before sharing anything beyond ID/name.
5. Implement messaging/video only as a separate approved integration; source contact counts do not mean calls can be made. Test denial, wrong-patient access and immediate revocation.

## Changelog
0.2.0 — preserved six attachments and recorded provenance; created normalized workflow tables plus original profile snapshots; built reproducible import, demo authentication and service role checks; implemented new request/acknowledgement/resolution, preferences, interactions, family grant/revoke, audit events and gated catalog retrieval; added eight automated tests, fresh example database, setup instructions, source PDF extraction and this report. No source cells changed, missing expanded columns invented, model trained, UI built, live messages sent or compliance certification performed.

## Complete file inventory
- `.gitignore` — generated project deliverable
- `README.md` — generated project deliverable
- `REFERENCE_REPORT.md` — generated project deliverable
- `SHA256SUMS.txt` — generated project deliverable
- `backend.py` — generated project deliverable
- `demo.py` — generated project deliverable
- `demo.sqlite` — generated project deliverable
- `demo_results.txt` — generated project deliverable
- `provenance.json` — generated project deliverable
- `requirements.txt` — generated project deliverable
- `schema.sql` — generated project deliverable
- `source_pdf_text.txt` — generated project deliverable
- `sources/Bedside_Buddy_Content_Library.json` — unchanged supplied source
- `sources/Bedside_Buddy_Data_Dictionary.csv` — unchanged supplied source
- `sources/Bedside_Buddy_Data_Report(1).pdf` — unchanged supplied source
- `sources/Bedside_Buddy_Findings.md` — unchanged supplied source
- `sources/Bedside_Buddy_Inspection_and_Methods.md` — unchanged supplied source
- `sources/Bedside_Buddy_Validated_Master.csv` — unchanged supplied source
- `test_results.txt` — generated project deliverable
- `tests/test_backend.py` — generated project deliverable
- `verification.json` — generated project deliverable
- `verification.json` — final integrity/foreign-key and manifest evidence.
- `SHA256SUMS.txt` — checksums of every other deliverable; excludes itself to avoid recursion.
