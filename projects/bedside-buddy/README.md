# Bedside Buddy

**Yahmeania Powell · ITAI 2277 · Phase 05 final delivery**

Bedside Buddy demonstrates the lifecycle of a routine bedside request and a consent-based family connection. The browser interface and local Python/SQLite backend use synthetic data.

## Submission reading order

| Order | File | Purpose |
| --- | --- | --- |
| 1 | [Final presentation](docs/01-Final-Presentation.pdf) · [PowerPoint](docs/01-Final-Presentation.pptx) | Patient, staff, and family workflows, architecture, and Phase 05 verification |
| 2 | [Technical report](docs/02-Final-Technical-Report.pdf) | Implementation, data, test results, and prototype boundaries |
| 3 | [User guide](docs/03-User-Guide.pdf) | Setup and instructions for each demo role |
| 4 | [20-minute presentation and demo](docs/04-Presentation-and-Demo.md) | Run of show, backup visuals, and discussion prompts |
| 5 | [Code walkthrough](docs/05-Code-Walkthrough.md) | Reviewer’s path through the JavaScript, Python, SQLite, and tests |
| 6 | [Phase 04 report](docs/06-Phase-04-Report.pdf) | Historical baseline for the final release |
| 7 | [Verification log](docs/07-Verification.txt) | Test cases and environment details |
| 8 | [Labeled source code](docs/08-Labeled-Source-Code.md) | Complete source in one file, with a guide to what every file does |

## Run the app

From the extracted project root, run:

```sh
cd app
python3 server.py --init --db phase05.sqlite --port 8879
```

Choose a demo password of at least 12 characters and open http://127.0.0.1:8879/. Use Python 3.10+ with SQLite FTS5. The core local demo uses the Python standard library and requires no API key. On future starts, omit `--init` to retain the saved demonstration data. Use synthetic information only.

Run the automated tests from `app/` with `python3 -m unittest discover -s tests -v`. The standard HTTP suite requires a writable temporary directory and permission to bind a local port.

## Voice and cloud conversation demo

Open [Start_AI_Bedside_Buddy.command](app/Start_AI_Bedside_Buddy.command), enter an API key in the hidden Terminal prompt, and enable **AI conversation** as the demo patient. The [cloud setup guide](app/CLOUD_SETUP.md) includes a short walkthrough for conversation follow-ups, voice preview, jokes, stories, and optional cloud reference documents.

## Patient dashboard music

Under **A small moment of company**, choose a track in **Music** and press Play. Three [original instrumental recordings](app/web/music/README.md) are included and play without a key or internet connection.

## Project folders

- [app/](app/) contains the application, synthetic inputs, tests, and optional configuration guides.
- [docs/](docs/) contains the submission materials. [Editable report and guide](docs/editable/) are provided as Word files.
- [showcase/](showcase/) contains backup screenshots of the demonstration.

This is a classroom simulation. In a real care setting, contact staff or use the established hospital call system.
