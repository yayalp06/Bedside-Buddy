# Activate Buddy's AI conversation

The cloud connection is implemented but requires your OpenAI API key and an available model ID. No key is included. Do not paste a key into chat, the browser, source files, or screenshots.

## Start

Requires Python 3.10+ with SQLite FTS5 support. No extra Python packages are needed. For AI mode you also need internet access and an OpenAI API account with access to your selected model. API requests may incur usage charges.

From this folder, run:

```sh
python3 server.py --ai --init --db buddy_local.sqlite --port 8879
```

Enter the API key at the hidden terminal prompt, enter a model ID available in your API account, and choose a demo password when asked. Key and model are held in the server process; the key is never returned to the browser or written by the app. On later launches omit `--init`:

```sh
python3 server.py --ai --db buddy_local.sqlite --port 8879
```

On macOS, `Start_AI_Bedside_Buddy.command` performs this first-run check for you. If the OS blocks the launcher, run the terminal command above.

Open http://127.0.0.1:8879 and sign in as `patient-demo` with your chosen demo password. In Talk with Buddy, enable **AI conversation (sends chat to OpenAI)**. The switch is off by default and unavailable until a key and model are configured. “AI ready” means configured, not a successful live credential check; the first reply verifies your account access.

Try: “I enjoy gardening. Can we talk about that?” followed by “What could I imagine planting there?” Buddy receives the recent conversation and matching knowledge articles. Each reply identifies AI or local knowledge mode. Source labels appear when retrieved articles support a reply.

To use environment-based configuration instead, set `OPENAI_API_KEY` and `OPENAI_MODEL` securely in the server environment and omit `--ai`. The app does not load a `.env` file. Never put the key directly in shell commands that may be saved to history.

## Knowledge library

The 36 starter articles cover app usage, privacy, request workflows, and nonclinical conversation topics. They are project-authored guidance and prompts, not an exhaustive database, clinical reference, or approved hospital policies. An AI model also uses its general knowledge for ordinary conversation. Hospital-specific facts require verified local articles.

The library is stored separately from patient records in `buddy_knowledge.sqlite`. It uses SQLite FTS5 lexical retrieval and sends at most five matching passages per turn. Short follow-ups also search recent user context. This is keyword retrieval, not semantic/vector search. It can grow without uploading the entire collection to the model each time; retrieval quality should be evaluated as the collection grows.

To import reviewed articles:

```sh
python3 knowledge_tool.py --db buddy_knowledge.sqlite --import-json knowledge/my_articles.json
python3 knowledge_tool.py --db buddy_knowledge.sqlite --search "visiting hours"
```

Use a JSON array with this format:

```json
[
  {
    "id": "unique-stable-article-id",
    "title": "Article title",
    "body": "Reviewed factual content, kept to one focused topic.",
    "tags": "related searchable words",
    "source": "Document title, owner, revision date, and reference URL if appropriate",
    "approved": true
  }
]
```

Review the content and sharing rights before setting approved to true. Import is transactional; repeated IDs replace existing articles. Restart Buddy after importing from another process. Starter article IDs are refreshed from starter.json at launch, so give your additions distinct IDs. Remove retired custom articles with a local SQLite administration tool while Buddy is stopped. Split long documents into focused passages (each field is limited to 12,000 characters). Do not import patient records, private medical details, secrets, or unreviewed clinical material.

## Privacy and behavior

AI is opt-in per browser sign-in. It sends chat messages, up to eight recent exchanges, and relevant articles to OpenAI. It does not automatically attach patient snapshots, saved notes, preferences, or the request queue. Anything a user types into chat can be sent, so use synthetic information only.

The app calls the Responses API with `store: false` and manually bounded conversation context. This disables response-object storage; it is not a claim of zero retention or regulatory compliance. See [official conversation-state documentation](https://developers.openai.com/api/docs/guides/conversation-state).

Session chat history is held in server memory, separate for each login token. Clear conversation or sign out to remove it; restarting the server clears all sessions. Clearing does not retract previous provider requests. Notes and requests saved separately remain in SQLite.

Model output uses a [structured response schema](https://developers.openai.com/api/reference/resources/responses/methods/create). It has no action tools or patient database access. A proposed request remains an unsaved draft until the patient confirms it. Requests never notify hospital staff in this prototype. Obvious urgent keywords receive a fixed call-button/staff response; this limited check is not triage or a comprehensive safety system. Model instructions direct care questions to staff and entertainment to the existing consent-controlled panel; these model behaviors need ongoing evaluation and are not guaranteed by a schema.

If a cloud request fails, Buddy displays an error rather than pretending AI answered. Check your key, model ID, account quota, connection, and system certificate setup; never disable TLS validation. You can turn AI off and use local knowledge search. Responses may take up to 25 seconds; the interface disables duplicate sends while waiting. This remains a single-process, single-request-at-a-time local demonstration.

## Verification limits

Automated tests use a fake model provider; no paid requests or real patient data were sent. Live model quality and credential access must be checked after activation. The existing patient/staff/family workflow remains supported. This is not a production healthcare application.
