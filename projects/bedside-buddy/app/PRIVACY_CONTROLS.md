# Bedside Buddy privacy and voice speaking notes

## Family access

We strengthened family access so patient consent starts a pending request. A staff member assigned to that patient must approve it and record a reason before the family connection opens. Staff can deny or revoke access, and patient withdrawal immediately blocks further family reads. Existing patient-only grants require staff review when an older database is upgraded. This ordinary invitation workflow does not replace the legal rights of patients or legally authorized representatives.

## Assigned staff review

Staff access is limited to assigned patients. Assigned staff can review submitted conversations and Buddy replies, saved notes and preferences, requests, submitted navigation questions, library searches, entertainment selections, and family decisions. Staff dashboard reads and access decisions are audited. Staff use Refresh review for new saved activity and can load older activity. This is not recording unsent typing, ambient audio, or continuous clinical monitoring.

The privacy notice explains that submitted content is retained for assigned staff review. Clearing the patient's chat view does not delete that review record. Unsent dictated drafts are not saved as conversations. The program logs that a local transcription occurred without saving its audio or draft text. Pressing Send saves the message and reply in the normal staff-review record.

## Sign in and session safeguards

Passwords use individual salts and password hashes. Sessions use random tokens, a 15 minute server idle limit, and an eight hour absolute limit. Client timers also lock and clear the dashboard after inactivity or the absolute limit. Five failed attempts for one username within five minutes temporarily block further attempts for that username. Backend role and assignment checks enforce permissions independently of visible buttons.

The local server checks request origin, limits input, uses parameterized database operations and transactions, and supplies browser security headers. These are prototype controls; shared demonstration credentials and the local development server are not a complete hospital identity or deployment system.

## Topics and input choices

We added suggested discussion topics and a searchable catalog generated from the stored knowledge articles. Patients see what Buddy can discuss instead of having to guess. Selecting a topic fills an example question without automatically submitting it. The selected topic ID helps the local reply use the correct article.

Patients can type a message or choose Speak to Buddy. Microphone capture starts only after an explicit action and microphone permission. The microphone selector and input meter help distinguish permission problems, silence, and transcription problems. Stop, Cancel, errors, signing out, hiding the page, and session locking release microphone resources. Patients review and edit their words before Send.

## Local speech recognition

Browser dictation was unreliable in the tested configurations, so we added an optional offline Vosk speech engine and English model. The browser records up to 30 seconds and resamples the audio to 16000 Hz mono 16 bit PCM. Stop listening sends the clip only to the program's loopback server for local transcription. No cloud speech service is used and no audio file is written to disk. The result returns as an editable draft; it is not automatically submitted to Buddy.

The patient-only transcription endpoint checks the session, role, origin, audio format, sample rate, and maximum size. Audio and the unsent transcript are processed in memory. Only an action record is added to the audit log. This design still needs approved transport, storage, identity, and operating procedures before any real hospital deployment.

## Voice output

Patients can select Buddy's voice and hear a sample. The program uses available on-device English voices, favors higher-quality voices when installed, and excludes novelty voices. Buddy's mouth follows speech start and completion. Stop speaking interrupts the voice, and reduced-motion mode avoids the repeated mouth animation. Voice quality depends on installed system voices.

## Tools and resources added

The speech component adds optional Vosk and its Python dependencies to the Python and SQLite backend. Browser capture uses Web Audio and microphone permission APIs. The English model download is approximately 39.3 MiB and its extracted files occupy 67.6 MiB. One development process loading the model and transcribing the official test clip peaked near 180 MiB resident memory. This is a single measurement, not a minimum specification or a hospital capacity benchmark.

## Current verification

All 45 Python tests pass. JavaScript checks cover permission handling, local-only recognition, capture and microphone cleanup, cancellation, stale events, PCM resampling, draft review, and rejection of measurable silence. The real local engine transcribed the provider's official test recording, and a live HTTP request verified the local transcription route.

On November 13 the user confirmed that text appeared after speaking and pressing Stop listening in the local-engine version. The microphone-to-editable-draft step is therefore confirmed by the user. We have not independently captured that successful draft or verified its subsequent reply and selected-voice playback. We do not claim a formal speech-accuracy benchmark.

## Accurate compliance statement

We implemented privacy and security controls that support a HIPAA-oriented design. Full HIPAA compliance has not been established, and the prototype is not cleared for real patient information. The hospital must complete its organizational risk analysis and deployment review, establish appropriate workforce access and patient-rights procedures, approve required vendor agreements, protect transport and storage with managed infrastructure and keys, and verify monitoring, incident response, retention, backups, and recovery. Current local SQLite records are not encrypted by this application and audit records are not tamper-resistant.

## Sources

HHS Security Rule summary https://www.hhs.gov/hipaa/for-professionals/security/laws-regulations/index.html

HHS risk analysis guidance https://www.hhs.gov/hipaa/for-professionals/security/guidance/guidance-risk-analysis/index.html

HHS cloud guidance https://www.hhs.gov/hipaa/for-professionals/special-topics/health-information-technology/cloud-computing/index.html

Vosk installation https://alphacephei.com/vosk/install

Vosk models https://alphacephei.com/vosk/models
