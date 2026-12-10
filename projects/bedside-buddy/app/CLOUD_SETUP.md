# Bedside Buddy cloud demo setup

This package adds optional cloud conversation, document search, and natural voice narration to the synthetic Bedside Buddy demo. It can also accept requests through a private HTTPS reverse proxy.

## Cloud model and voice

Open **Start_AI_Bedside_Buddy.command** on macOS. In Terminal, paste your OpenAI API key at the hidden prompt. On first launch, also choose a demo password with at least 12 characters. Open http://127.0.0.1:8879/, sign in as `patient-demo`, and enable **AI conversation for synthetic demo messages only**. Select **Preview voice** to hear Marin. You can also start the app with `python3 server.py --ai --db buddy_local.sqlite --port 8879`. Add `--init` for a fresh database.

The server can read `OPENAI_API_KEY` from its environment. `OPENAI_MODEL` overrides the default `gpt-4.1`; choose a Responses model that supports structured output and file search if you configure a reference collection. API access and usage are billed through the key's project. Keep the key out of screenshots, code, and the ZIP.

### Two-minute demo

1. Tell Buddy “I like gardening, especially herbs.” Follow with “What could I grow on a sunny windowsill?” Buddy gets the recent turns for context.
2. Under **Preferences & permissions**, enable entertainment. In **A small moment of company**, choose an audience and select **Read a joke**, then **Read a story**. Buddy asks OpenAI for an original joke or story. A label identifies generated content or a local library fallback. **Read aloud again** and **Stop speaking** control playback.
3. For spoken input, use **Speak to Buddy**, review the transcript, then select **Send**. Audio input stays in the existing on-device workflow.

Cloud voice uses OpenAI's speech API with the AI-generated Marin voice and distinct delivery for conversation, stories, and jokes. Buddy falls back to the selected on-device English voice if cloud narration fails. OpenAI currently lists January 6, 2027 as the shutdown date for this speech model. That provider change will require migration for cloud voice. [OpenAI speech reference](https://developers.openai.com/api/reference/python/resources/audio/subresources/speech/methods/create)

### If cloud chat reports an error

Restart the AI launcher after an app update and re-enter the key when prompted. Buddy displays connection, credential, quota, and model-access failures directly in the conversation. On macOS, if Python has no configured certificate file or directory, Buddy uses the system certificate bundle and still verifies the HTTPS connection.

## Cloud reference collection

Create an OpenAI vector store and upload reviewed, non-sensitive documents appropriate for this synthetic demo. Set `BUDDY_KNOWLEDGE_STORE` to the store ID and confirm the documents have finished indexing. The demo searches that collection during opted-in AI conversations and displays file citations returned with a reply. General conversation uses the model’s knowledge. With a configured collection, ask a question covered by a document and check the Library references shown with the answer. Entertainment generation receives only the entertainment type, selected audience, and a predefined theme. It does not send chat history or patient records. Keep patient records out of the reference collection.

## Private HTTPS deployment

Use a host that can run Python 3.10+ with SQLite FTS5 and has persistent storage. The existing server listens on loopback. Run a private HTTPS reverse proxy on the same host, preserve the external Host header, and set `BUDDY_PUBLIC_ORIGIN` to the exact HTTPS origin. The application verifies the origin and uses Secure session cookies for HTTPS mode. Store the application and knowledge SQLite files on persistent storage using `--db` and `--knowledge-db`. Initialize the application database once, using `--init` with an interactive session. Keep the demo behind host-level access controls, apply request limits at the proxy, and use synthetic accounts and data.

Hosting, a live OpenAI account, provider billing, and the document collection must be configured separately. The existing Python server is intended for a limited private classroom demo. Hosting it does not establish suitability for clinical use.
