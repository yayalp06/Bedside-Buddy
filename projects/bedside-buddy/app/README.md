# Bedside Buddy — AI and Knowledge Companion

Complete local classroom prototype with a blue, red, and white interface, animated Buddy character, searchable knowledge, an optional AI conversation backend, and patient/staff/family workflows. Uses Python 3.10+ and the standard library; no packages or internet connection needed to run.

## Activate natural AI conversation

Follow [AI_SETUP.md](AI_SETUP.md) to enter your API key securely in the terminal and select a model. No key is bundled; live AI requires this setup. See [CLOUD_SETUP.md](CLOUD_SETUP.md) for cloud voice, document search, and private hosting configuration. The patient must enable AI conversation after signing in. Without AI configuration, Buddy uses clearly labeled local knowledge responses.

## Start the app

Open a terminal in this folder and run:

```sh
python3 server.py --init --db my_buddy.sqlite --port 8879
```

Choose a demo password with at least 12 characters when prompted. Open http://127.0.0.1:8879 in a browser. Use the numeric address exactly; localhost is intentionally rejected by the host check.

On later launches, keep your saved data with:

```sh
python3 server.py --db my_buddy.sqlite --port 8879
```

Press Ctrl+C in the terminal to stop. If the port is busy, choose another port in the command and browser address. To start a fresh demonstration, use --init with a new database filename. Existing databases are never overwritten.

On macOS, you can also double-click `Start_Bedside_Buddy.command`. It changes to this folder, initializes its database on the first run, and starts the app. Open the printed URL. If macOS blocks the launcher, use the terminal commands above.

## Demo accounts

All four accounts use the password you choose during initialization:

| Username | Role |
| --- | --- |
| patient-demo | Patient 100001, Alex Bennett |
| patient-other | Patient 100002, for isolation demonstrations |
| staff-demo | Simulated request desk |
| family-demo | Minimal patient connections after explicit consent |

## Five-minute presentation

1. Sign in as patient-demo. Select “I would like water.” Buddy drafts a request; confirm it to save. It appears in request history.
2. Save an activity or meal preference and a personal note.
3. Sign out, then sign in as staff-demo. Acknowledge the request with a note, then resolve it. Patient history reflects its status when refreshed.
4. Sign in as patient-demo and submit consent for family-demo and have assigned staff approve it under “People you choose.” Sign in as family-demo to see the approved connection, shared updates, and message threads.
5. Revoke the grant as the patient, then refresh the family view to verify the connection disappears.
6. Demonstrate entertainment permission and withdrawal. Jokes and stories are available when the patient has given permission and the selection matches the audience, including while a request is open.

## Room preferences

In **A little more like you**, the patient can save temperature, lighting, noise, window shades, privacy curtain, TV and music, rest environment, and which side to keep essentials within reach. Each setting offers **No preference**. Assigned staff see saved choices under **Patient dashboard review → Saved preferences**. Saving records the choices in the demo database.

## Family updates and messages

After consent and assigned-staff approval, the patient can share a mood check-in or message under **People you choose**. Assigned staff can share a care update and answer family messages in **Patient dashboard review**. The patient or assigned staff can also post a note under **Meal updates**. The family dashboard shows shared mood check-ins, meal updates, and care updates, plus separate message threads with the patient and assigned staff. Meal updates are notes that someone explicitly shares, such as whether lunch arrived or what the patient ate. Use **Refresh updates and messages** to check for replies. Assigned staff can read the full history of both message threads for the current approved connection. The patient and family thread is read-only in staff view. Other view sections show up to 30 recent entries. The demo sends no external message alerts.

Updates and messages are scoped to one patient, one approved family account, and one approval period. A new approval starts with empty threads. The dashboard displays only what was deliberately shared through these controls. Private notes, Buddy chat, and staff records are outside the family view.

## Included behavior

- CSS robot illustration with blinking eyes and reduced-motion support.
- Searchable SQLite library with 36 starter articles, optional OpenAI Responses API conversation, bounded session context, source references, and request drafts requiring confirmation. Session history is held in server memory and clears on sign-out or explicit clear.
- Durable SQLite requests, preferences, notes, permissions, staff actions, and audit records.
- Role restrictions and patient isolation enforced by the backend.
- 100 synthetic profiles imported without rewriting original source strings; source scenarios remain distinct from live demo requests.
- 34 catalog records; the interface offers the included six jokes and six short stories where permitted.
- Loopback-only HTTP adapter, same-origin checks, HttpOnly session cookies, salted password hashes, and static content security policy.

## Verification

```sh
python3 -m unittest discover -s tests -v
```

See the [Phase 05 verification log](../docs/07-Verification.txt) for the original 50-case run and the 51-case family dashboard follow-up. Earlier browser and local speech checks are recorded in VERIFICATION.md and SPEECH_SETUP.md.

The original command-line demo is still available via `python3 demo.py --db separate_demo.sqlite`.

## Scope

This is a synthetic classroom prototype. The robot is a screen illustration. Chat uses a configured cloud model only after opt-in; local knowledge mode is article-based. There is no always-on microphone, physical robot control, clinical monitoring, hospital notification, live family messaging/calling, or EHR integration. For real needs use the hospital call system or staff. Do not enter real patient data or passwords.

Sessions are held in memory and end on server restart. A browser reload returns to the sign-in screen. Staff-approved family connections share the synthetic patient name and ID and explicitly shared updates and messages. Access is checked on every read and write. No production security, regulatory certification, MFA, encryption at rest, or tamper-resistant auditing is claimed. Keep the app local. REFERENCE_REPORT.md describes inherited source limitations and provenance; this README supersedes its older implementation-status statements.

## Edit site wording

Start with `--edit-words` to enable the local wording editor, then open `/editor` or click **Edit site wording** in the header. Change any listed phrase, click **Save wording**, then refresh the site preview. Find wording filters the list. Restore original wording prepares defaults; click Save to apply. Saved changes live in `wording.json` and persist across restarts. Keep that file when moving or repackaging the app. The editor is for local authoring; omit `--edit-words` when presenting the app to others. It does not edit patient records, knowledge articles, or AI-generated answers.

## Spoken replies and animated mouth

Buddy reads new chat replies, navigation answers, jokes, and stories aloud using your browser’s built-in speech voice. The mouth moves smoothly while the voice is speaking and returns to its smile when finished or stopped. Use **Read Buddy’s replies, jokes, and stories aloud** to turn speech off, or **Stop speaking** to interrupt a reply. Sending a new message, clearing the conversation, or signing out also stops speech. Your browser/operating system controls available voices; speech availability and voice quality vary. Reduced-motion mode uses a steady speaking mouth. This is a speech-linked animation, not phoneme-level lip synchronization.

## Staff review and family approval

Patient consent creates pending family access. A staff member assigned to that patient must approve it with a recorded reason. Patient withdrawal or staff revocation immediately blocks further family reads. Family can open shared updates and message threads while the approval is active. This ordinary demo connection workflow does not decide legal representative rights.

Staff use Patient dashboard review to read saved chat messages and replies, submitted navigation questions, historical library searches, displayed entertainment selections, notes, preferences, requests, and review decisions for assigned patients. Review actions are audited. Refresh review loads recent activity; Load older activity retrieves older records. Clearing the patient conversation view does not erase the staff record. A privacy notice explains this before use. Unsubmitted typing is not recorded.

The two starter demo patients are explicitly assigned to staff-demo at initialization. Existing databases start with no new staff assignments. A trusted local operator with database filesystem access can assign or remove access, for example:

```sh
python3 server.py --db my_buddy.sqlite --assign-staff staff-demo:100001
python3 server.py --db my_buddy.sqlite --unassign-staff staff-demo:100001
```

Server sessions have a 15-minute idle limit and an 8-hour absolute limit; the dashboard also clears on client timeout. Five failed sign-ins for a username within five minutes temporarily block further attempts for that username. These are prototype controls, not a replacement for hospital identity management and MFA.

Speech now prefers available on-device English voices and offers a voice selector and sample button. Remote browser voices are excluded. Voice quality depends on installed voices. The AI switch label omits the parenthetical provider reference; the separate data-sharing explanation remains visible.

## Hospital deployment status

This remains a synthetic local prototype and is not cleared for real patient information. The Python development server, local plaintext SQLite data and activity logs, shared demonstration credentials, and optional uncontracted AI configuration are not a complete hospital deployment. No formal HIPAA compliance determination is claimed. Hospital deployment still requires organizational risk analysis, approved identity and access management, protected transport and storage with key management, approved vendors and required business associate agreements, retention and access-rights policies, operational monitoring, tested backups and recovery, incident response, workforce procedures, and a deployment security review. Activity logs are durable but are not tamper-resistant or independently backed up.

## Finding topics and choosing speech or text

Talk with Buddy now shows six suggested topic buttons and a searchable Browse all topics list generated from the current knowledge library. Choosing a topic fills an example question without sending it. Send submits the question and selected topic ID so local mode uses the matching article. Patients can also write their own questions.

The composer offers Type a message and Speak to Buddy. Dictation requires browser support for on-device English recognition and an installed English speech pack. The app checks availability without starting the microphone. A separate download button lets the user install the browser language pack. Start listening requires an explicit action and microphone permission. Stop listening finishes transcription; Cancel dictation discards that dictation and retains the original typed draft. Patients review and edit the transcript before Send. No automatic submission or cloud recognition fallback is implemented. The app does not save microphone audio. Changing pages, hiding the tab, signing out, or locking the session stops active dictation. Unsupported browsers keep typing available.

The browser demonstration confirmed topic selection, a matching local reply, topic filtering, mode switching, and the downloadable-language-pack state. Microphone capture and transcription accuracy were not tested with actual audio. The dictation lifecycle was tested using simulated recognition events.

## Optional offline speech engine

When configured with --speech-model, Buddy prefers a local Vosk transcription service instead of browser dictation. Patients record up to 30 seconds and press Stop listening to create an editable transcript; Send submits it as a message. Audio is processed in memory by the loopback server and is not saved. The patient-only endpoint checks origin, session, input format, and clip size. See SPEECH_SETUP.md. Core application features remain standard-library based; the optional speech engine adds the dependencies in requirements-speech.txt and a separately downloaded model.

Live test update November 13: the user confirmed that the local-engine version produced text after speech capture and Stop listening. The voice-to-editable-draft step is therefore user-confirmed. Dictated-message reply/audio playback remains a separate check.
