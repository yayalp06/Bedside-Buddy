# Local speech setup

The program can use an optional offline speech engine when browser dictation is unavailable. The browser records a short clip only after the patient presses Start listening and grants microphone access. Stop listening ends capture and sends mono PCM to the same loopback program for transcription. The transcript is an editable unsent draft. Only Send adds it to Buddy's conversation. Audio is not written to disk or included in the audit log. Cancel discards the pending draft and stops capture.

## Install the optional engine

Use a Python environment supported by the Vosk package for your operating system. The live demonstration used Python 3.12 with Vosk 0.3.44 on macOS.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-speech.txt
```

Download the English small model from the official Vosk model page and extract it into a models folder:

https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip

Then start the existing demonstration database with its model folder:

```sh
.venv/bin/python server.py --db my_buddy.sqlite --port 8879 --speech-model models/vosk-model-small-en-us-0.15
```

Initialize a new database first with --init if necessary. Do not overwrite a database containing saved demonstration work.

## Current limits

English only. Clips are limited to 30 seconds. The browser resamples to 16000 Hz, one channel, 16-bit PCM. The server validates sample rate, base64 encoding, clip length, and patient authorization. Transcripts are capped at 1000 characters for the message field. Silent capture is rejected before transcription when measurable silence is detected. No cloud speech recognition fallback is enabled.

The model download is approximately 39.3 MiB and its extracted files occupy 67.6 MiB. A measured Python process loading the model and transcribing the official 8.3-second test clip peaked at approximately 180 MiB resident memory on the development computer. This is an observation from one test, not a minimum hardware specification or a hospital load benchmark.

## Verification status

45 automated Python tests pass. JavaScript tests cover capture cleanup, permission errors, stale callbacks, local-engine selection, PCM resampling, reviewed drafts, and silence rejection. The actual installed offline engine successfully transcribed the official Vosk test recording; this was an engine check, not a recording of the user's speech. On November 13, the user confirmed that text appeared after the live microphone recording was stopped. This verifies the microphone-to-draft step by user report. Transcript accuracy across speakers and environments, and the reply/read-aloud step for that particular dictated message, have not been independently verified.

This is still a loopback-only synthetic prototype. Real hospital use needs approved infrastructure, protected storage and transport, identity controls, policies, and review; installing an offline model does not establish HIPAA compliance.

## Sources and model provenance

- Vosk installation: https://alphacephei.com/vosk/install
- Official models: https://alphacephei.com/vosk/models
- Model: vosk-model-small-en-us-0.15
- Download SHA256: 30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498
- Model license listed by the provider: Apache 2.0
- Engine test recording: https://raw.githubusercontent.com/alphacep/vosk-api/master/python/example/test.wav
