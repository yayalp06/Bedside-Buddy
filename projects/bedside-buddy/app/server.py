"""Loopback-only synthetic demo web adapter. Standard library; no hosting."""

import argparse, getpass, json, os, secrets, sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit
from backend import Backend, ROOT
from companion import (
    Companion,
    DEFAULT_MODEL,
    Knowledge,
    AIUnavailable,
    SPEECH_STYLE,
    synthesize_cloud_speech,
)
from speech import LocalSpeech, SpeechUnavailable


def companion_for(server):
    if not hasattr(server, "companion"):
        k = Knowledge()
        k.load(ROOT / "knowledge/starter.json")
        server.companion = Companion(k)
    return server.companion


# HTTP route dispatch and session cookie handling
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data, cookie=None, mime="application/json"):
        body = json.dumps(data).encode() if mime == "application/json" else data
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Permissions-Policy",
            "camera=(), microphone=(self), geolocation=(), on-device-speech-recognition=(self)",
        )
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self'; media-src 'self' blob:; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def token(self):
        c = SimpleCookie()
        c.load(self.headers.get("Cookie", ""))
        return c["session"].value if "session" in c else ""

    def valid_host(self):
        return self.headers.get("Host") == urlsplit(self.public_origin()).netloc

    def public_origin(self):
        return (
            getattr(self.server, "public_origin", None)
            or f"http://127.0.0.1:{self.server.server_port}"
        )

    def session_cookie(self, value):
        return value + (
            "; Secure" if self.public_origin().startswith("https://") else ""
        )

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error": "Invalid host"})
        path = urlsplit(self.path).path
        if path == "/copy.js":
            words = json.loads((ROOT / "wording_defaults.json").read_text())
            words.update(json.loads((ROOT / "wording.json").read_text()))
            script = (
                "window.BUDDY_COPY="
                + json.dumps(words)
                + '; window.copyText=t=>window.BUDDY_COPY[t]??t; document.addEventListener("DOMContentLoaded",()=>{const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=walk.nextNode()){const t=n.textContent.trim();if(Object.hasOwn(window.BUDDY_COPY,t))n.textContent=n.textContent.replace(t,window.BUDDY_COPY[t]);}'
                + (
                    'const a=document.createElement("a");a.href="/editor";a.textContent="Edit site wording";a.className="wording-link";document.querySelector("header").append(a);'
                    if getattr(self.server, "edit_words", False)
                    else ""
                )
                + "});"
            )
            return self.reply(200, script.encode(), mime="text/javascript")
        if path in ("/editor", "/editor.js"):
            if not getattr(self.server, "edit_words", False):
                return self.reply(404, {"error": "Editor is not enabled"})
            filename = "editor.html" if path == "/editor" else "editor.js"
            return self.reply(
                200,
                (ROOT / "web" / filename).read_bytes(),
                mime=(
                    "text/html; charset=utf-8"
                    if path == "/editor"
                    else "text/javascript"
                ),
            )
        if path == "/wording":
            if not getattr(self.server, "edit_words", False):
                return self.reply(404, {"error": "Editor is not enabled"})
            return self.reply(
                200,
                {
                    "defaults": json.loads(
                        (ROOT / "wording_defaults.json").read_text()
                    ),
                    "saved": json.loads((ROOT / "wording.json").read_text()),
                },
            )
        if path in (
            "/music/window-light.wav",
            "/music/evening-ferry.wav",
            "/music/small-sunday.wav",
        ):
            track = ROOT / "web" / "music" / path.rsplit("/", 1)[1]
            return self.reply(200, track.read_bytes(), mime="audio/wav")
        if path in ("/", "/app.js", "/style.css", "/navigation.js", "/dictation.js"):
            name = {
                "/": "index.html",
                "/dictation.js": "dictation.js",
                "/navigation.js": "navigation.js",
                "/app.js": "app.js",
                "/style.css": "style.css",
            }[path]
            mime = {
                "/": "text/html; charset=utf-8",
                "/dictation.js": "text/javascript",
                "/navigation.js": "text/javascript",
                "/app.js": "text/javascript",
                "/style.css": "text/css",
            }[path]
            return self.reply(200, (ROOT / "web" / name).read_bytes(), mime=mime)
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        origin = self.public_origin()
        if (
            not self.valid_host()
            or self.headers.get("Origin") != origin
            or self.headers.get("X-Buddy-Request") != "1"
        ):
            return self.reply(403, {"error": "Same-origin request required"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = (
                1281000
                if self.path == "/api/transcribe"
                else 100000 if self.path == "/api/wording" else 20000
            )
            if size < 2 or size > limit:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected object")
            if urlsplit(self.path).path == "/api/wording":
                if not getattr(self.server, "edit_words", False):
                    return self.reply(403, {"error": "Editor is not enabled"})
                defaults = json.loads((ROOT / "wording_defaults.json").read_text())
                if any(
                    k not in defaults
                    or not isinstance(v, str)
                    or not v.strip()
                    or len(v) > 3000
                    for k, v in data.items()
                ):
                    raise ValueError("Invalid wording")
                target = ROOT / "wording.json"
                temp = target.with_suffix(".tmp")
                temp.write_text(json.dumps(data, indent=2))
                temp.replace(target)
                return self.reply(200, {"saved": True})
            b = self.server.backend
            token = self.token()
            path = urlsplit(self.path).path
            if path == "/api/login":
                username, password = data.get("username"), data.get("password")
                if not isinstance(username, str) or not isinstance(password, str):
                    raise ValueError("Expected credentials")
                new_token = b.login(username, password)
                companion_for(self.server).clear(token)
                b.logout(token)
                token = new_token
                return self.reply(
                    200,
                    b.identity(token),
                    self.session_cookie(
                        f"session={token}; HttpOnly; SameSite=Strict; Path=/"
                    ),
                )
            if path == "/api/logout":
                companion_for(self.server).clear(token)
                b.logout(token)
                return self.reply(
                    200,
                    {},
                    self.session_cookie(
                        "session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
                    ),
                )
            user = b.identity(token)
            pid = user["patient_id"]
            if path == "/api/cloud-voice":
                b._auth(token, ["patient"], pid)
                companion = companion_for(self.server)
                if not companion.status()["ai_available"]:
                    raise AIUnavailable("Cloud voice is unavailable.")
                text, style = data.get("text"), data.get("style")
                if (
                    not isinstance(text, str)
                    or not 1 <= len(text.strip()) <= 4096
                    or not isinstance(style, str)
                    or style not in SPEECH_STYLE
                ):
                    raise ValueError("Invalid narration")
                return self.reply(
                    200,
                    synthesize_cloud_speech(text, style, companion.key),
                    mime="audio/mpeg",
                )
            if path in (
                "/api/chat",
                "/api/chat-status",
                "/api/chat-clear",
                "/api/knowledge",
                "/api/knowledge-topics",
            ):
                b._auth(token, ["patient"], pid)
                companion = companion_for(self.server)
                if path == "/api/chat":
                    text, cloud = data.get("text"), data.get("cloud", False)
                    if (
                        not isinstance(text, str)
                        or not text.strip()
                        or len(text) > 1000
                        or type(cloud) is not bool
                    ):
                        raise ValueError("Invalid message")
                    topic_id = data.get("topic_id")
                    if topic_id is not None:
                        companion.knowledge.article(topic_id)
                    turn = b.record_dashboard(
                        token,
                        "chat_user",
                        {
                            "text": text.strip(),
                            "mode": "ai" if cloud else "local",
                            "topic_id": topic_id,
                        },
                    )
                    try:
                        result = companion.chat(token, text, cloud, topic_id)
                    except AIUnavailable:
                        b.record_dashboard(
                            token,
                            "chat_error",
                            {"turn_id": turn, "text": "Reply could not be completed."},
                        )
                        raise
                    b.record_dashboard(
                        token,
                        "chat_buddy",
                        {
                            "turn_id": turn,
                            "text": result["reply"],
                            "mode": result["mode"],
                            "sources": result["sources"],
                            "draft_request": result["draft_request"],
                        },
                    )
                elif path == "/api/chat-status":
                    result = companion.status()
                elif path == "/api/knowledge-topics":
                    result = companion.knowledge.topics()
                elif path == "/api/chat-clear":
                    companion.clear(token)
                    b.record_dashboard(
                        token,
                        "chat_clear",
                        {
                            "text": "Patient cleared the conversation view. Staff review records retained."
                        },
                    )
                    result = {}
                else:
                    result = companion.knowledge.search(data.get("query", ""))
                    b.record_dashboard(
                        token,
                        "library_search",
                        {
                            "query": data.get("query", ""),
                            "results": [x["id"] for x in result],
                        },
                    )
            elif path in ("/api/speech-status", "/api/transcribe"):
                b._auth(token, ["patient"], pid)
                engine = getattr(self.server, "speech", None) or LocalSpeech()
                if path == "/api/speech-status":
                    result = engine.status()
                else:
                    result = engine.transcribe(data.get("pcm"), data.get("sample_rate"))
                    # The transcript remains an unsent draft. Do not save audio or draft text.
                    with b.db:
                        b.audit(user["id"], "transcribe_unsent_draft", pid)
            elif path == "/api/staff-patients":
                result = b.staff_patients(token)
            elif path == "/api/staff-dashboard":
                result = b.staff_dashboard(
                    token, data.get("patient_id"), data.get("before")
                )
            elif path in ("/api/family-communication", "/api/family-post"):
                result = b.family_communication(
                    token,
                    data.get("patient_id"),
                    data.get("family_id"),
                    data.get("channel"),
                    data.get("body"),
                    data.get("revision"),
                    send=path == "/api/family-post",
                )
            elif path == "/api/family-review":
                result = b.review_family(
                    token,
                    data.get("patient_id"),
                    data.get("family_id"),
                    data.get("decision"),
                    data.get("reason"),
                    data.get("revision"),
                )
            elif path == "/api/dashboard-activity":
                kind = data.get("kind")
                if kind == "navigation":
                    question, answer = data.get("question"), data.get("answer")
                    if (
                        not isinstance(question, str)
                        or not question.strip()
                        or len(question) > 500
                        or not isinstance(answer, str)
                        or len(answer) > 3000
                    ):
                        raise ValueError("Invalid navigation activity")
                    b.record_dashboard(
                        token, "navigation", {"question": question, "answer": answer}
                    )
                elif kind == "entertainment":
                    selected = b.db.execute(
                        "SELECT payload FROM content_catalog WHERE id=?",
                        (data.get("content_id"),),
                    ).fetchone()
                    if not selected:
                        raise ValueError("Unknown content")
                    item = json.loads(selected[0])
                    allowed = b.content(
                        token, pid, item["content_type"], data.get("audience")
                    )
                    if not any(x["content_id"] == item["content_id"] for x in allowed):
                        raise PermissionError("Content not permitted")
                    b.record_dashboard(
                        token,
                        "entertainment",
                        {
                            "content_id": item["content_id"],
                            "title": item.get("title", ""),
                            "text": item["text"],
                        },
                    )
                else:
                    raise ValueError("Invalid dashboard activity")
                result = {}
            elif path == "/api/state":
                result = (
                    b.patient_state(token)
                    if user["role"] == "patient"
                    else (
                        b.queue(token)
                        if user["role"] in ("staff", "admin")
                        else b.family_state(token)
                    )
                )
            elif path == "/api/request":
                result = {
                    "id": b.request(token, pid, data.get("text"), data.get("priority"))
                }
            elif path == "/api/preference":
                result = b.set_preference(
                    token, pid, data.get("key"), data.get("value")
                )
            elif path == "/api/room-preferences":
                result = b.set_room_preferences(token, pid, data)
            elif path == "/api/interaction":
                result = {"id": b.interact(token, pid, data.get("text"))}
            elif path == "/api/permission":
                result = b.family_permission(
                    token, pid, data.get("family_id"), data.get("granted")
                )
            elif path == "/api/content":
                cloud = data.get("cloud", False)
                kind, audience = data.get("kind"), data.get("audience")
                if type(cloud) is not bool or (cloud and (
                    kind not in ("joke", "story") or audience not in (
                        "adult", "teen", "child_with_caregiver", "caregiver_read_aloud"
                    )
                )):
                    raise ValueError("Invalid entertainment selection")
                result = b.content(
                    token,
                    pid,
                    kind,
                    audience,
                    explain=cloud or data.get("explain") is True,
                )
                if cloud and result["items"]:
                    try:
                        text = companion_for(self.server).generate_entertainment(kind, audience)
                        item = {
                            "content_id": None,
                            "title": "Buddy’s joke" if kind == "joke" else "Buddy’s story",
                            "text": text,
                            "mode": "ai",
                        }
                    except AIUnavailable:
                        item = {**secrets.choice(result["items"]), "mode": "local"}
                    b.record_dashboard(token, "entertainment", {
                        "content_id": item["content_id"],
                        "title": item.get("title", ""),
                        "text": item["text"],
                        "mode": item["mode"],
                    })
                    result["items"] = [item]
            elif path == "/api/acknowledge":
                if type(data.get("resolve", False)) is not bool:
                    raise ValueError("Invalid resolution flag")
                result = b.acknowledge(
                    token, data.get("id"), data.get("note"), data.get("resolve", False)
                )
            else:
                return self.reply(404, {"error": "Not found"})
            self.reply(200, {"data": result})
        except (AIUnavailable, SpeechUnavailable) as exc:
            self.reply(503, {"error": str(exc)})
        except PermissionError:
            self.reply(403, {"error": "Sign-in or permission required"})
        except (ValueError, TypeError, sqlite3.IntegrityError):
            self.reply(400, {"error": "Invalid input; check the form and try again"})


# First-run setup and synthetic account creation
def initialize(path, password):
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError("Use at least 12 characters")
    if Path(path).exists():
        raise ValueError("Database already exists; choose a new path")
    b = Backend(path)
    try:
        b.bootstrap(secrets.token_urlsafe(32))
        admin = b.db.execute("SELECT id FROM users WHERE role='admin'").fetchone()
        # Bootstrap's random administrator secret is intentionally discarded.
        for uid, role, pid in [
            ("patient-demo", "patient", "100001"),
            ("staff-demo", "staff", None),
            ("family-demo", "family", None),
            ("patient-other", "patient", "100002"),
        ]:
            if not b.db.execute("SELECT 1 FROM patients LIMIT 1").fetchone():
                # Import via a temporary authenticated bootstrap session.
                t = secrets.token_urlsafe(32)
                b.sessions[t] = admin[0]
                b.import_sources(
                    t,
                    ROOT / "sources/Bedside_Buddy_Validated_Master.csv",
                    ROOT / "sources/Bedside_Buddy_Content_Library.json",
                )
                b.logout(t)
            b._user(uid, role, pid, password)
        t = secrets.token_urlsafe(32)
        b.sessions[t] = admin[0]
        for pid in ("100001", "100002"):
            b.assign_staff(t, "staff-demo", pid)
        b.logout(t)
    finally:
        b.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="ui_demo.sqlite")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--init", action="store_true")
    parser.add_argument(
        "--edit-words", action="store_true", help="Enable the local site wording editor"
    )
    parser.add_argument(
        "--ai",
        action="store_true",
        help="Prompt for an API key if OPENAI_API_KEY is unset",
    )
    parser.add_argument("--knowledge-db", default="buddy_knowledge.sqlite")
    parser.add_argument(
        "--speech-model",
        help="Optional Vosk model folder for offline local speech transcription",
    )
    parser.add_argument(
        "--assign-staff",
        action="append",
        default=[],
        metavar="STAFF_ID:PATIENT_ID",
        help="Local operator assignment for an existing database; repeat for each patient",
    )
    parser.add_argument(
        "--unassign-staff",
        action="append",
        default=[],
        metavar="STAFF_ID:PATIENT_ID",
        help="Local operator removal of a staff assignment",
    )
    args = parser.parse_args()
    key = os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("OPENAI_MODEL") or DEFAULT_MODEL
    public_origin = os.environ.get("BUDDY_PUBLIC_ORIGIN", "").rstrip("/")
    if public_origin:
        parsed = urlsplit(public_origin)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            parser.error("BUDDY_PUBLIC_ORIGIN must be one HTTPS origin")
        if args.edit_words:
            parser.error("The wording editor is available in loopback mode only")
    if args.ai:
        key = key or getpass.getpass("OpenAI API key (hidden; kept in memory): ").strip()
        if not key:
            parser.error("An API key is required for --ai")
    if args.init:
        if Path(args.db).exists():
            parser.error(
                "Database already exists. Omit --init to reopen it or choose a new --db path."
            )
        try:
            initialize(
                args.db,
                getpass.getpass(
                    "Choose a demo password for all four demo accounts (12+ characters): "
                ),
            )
        except ValueError as exc:
            parser.error(str(exc))
    if not Path(args.db).exists():
        parser.error("Run with --init first")
    if args.assign_staff or args.unassign_staff:
        b = Backend(args.db)
        try:
            actor = b.db.execute("SELECT id FROM users WHERE role='admin'").fetchone()
            if not actor:
                parser.error("No local administrator exists")
            t = secrets.token_urlsafe(32)
            b.sessions[t] = actor["id"]
            for specs, assigned in [
                (args.assign_staff, True),
                (args.unassign_staff, False),
            ]:
                for spec in specs:
                    pieces = spec.split(":")
                    if len(pieces) != 2:
                        parser.error("Assignments must be STAFF_ID:PATIENT_ID")
                    b.assign_staff(t, pieces[0], pieces[1], assigned)
            b.logout(t)
            print(
                "Staff assignments updated and audited. No server started.", flush=True
            )
        finally:
            b.close()
        return
    server = HTTPServer(("127.0.0.1", args.port), Handler)
    server.backend = Backend(args.db)
    server.edit_words = args.edit_words
    server.public_origin = public_origin
    knowledge = Knowledge(args.knowledge_db)
    knowledge.load(ROOT / "knowledge/starter.json")
    server.companion = Companion(knowledge, key=key, model=model)
    server.speech = LocalSpeech(args.speech_model)
    print(
        (
            "AI configured."
            if server.companion.status()["ai_available"]
            else "Local knowledge mode. Use --ai to configure AI conversation."
        ),
        flush=True,
    )
    print(
        f"Bedside Buddy local demo: http://127.0.0.1:{server.server_port}", flush=True
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.backend.close()
        knowledge.close()
        server.server_close()


if __name__ == "__main__":
    main()
