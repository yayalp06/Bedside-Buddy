"""Local synthetic-data demo service. No network listener or clinical functions."""

import csv, hashlib, hmac, json, secrets, sqlite3, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Backend:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        schema = (ROOT / "schema.sql").read_text()
        self.db.executescript(schema)
        self._upgrade_family_channels(schema)
        # Existing patient grants fail closed until reviewed by assigned staff.
        columns = {
            row["name"]
            for row in self.db.execute("PRAGMA table_info(family_permissions)")
        }
        for name, definition in [
            ("review_status", "TEXT NOT NULL DEFAULT 'pending'"),
            ("reviewed_by", "TEXT REFERENCES users(id)"),
            ("review_reason", "TEXT NOT NULL DEFAULT ''"),
            ("reviewed_at", "TEXT"),
            ("revision", "INTEGER NOT NULL DEFAULT 1"),
        ]:
            if name not in columns:
                self.db.execute(
                    "ALTER TABLE family_permissions ADD COLUMN "
                    + name
                    + " "
                    + definition
                )
        self.db.commit()
        self.sessions = {}
        self.session_times = {}
        self.failed_logins = {}
        self.idle_seconds = 15 * 60
        self.maximum_session_seconds = 8 * 60 * 60

    def _upgrade_family_channels(self, schema):
        """Expand the old channel constraint while keeping existing conversation history."""
        table = "CREATE TABLE IF NOT EXISTS family_communications ("
        index = "CREATE INDEX IF NOT EXISTS family_communications_thread"
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            definition = self.db.execute(
                "SELECT sql FROM sqlite_master WHERE name='family_communications'"
            ).fetchone()[0]
            if "'meal'" in definition:
                return
            self.db.execute(
                "ALTER TABLE family_communications RENAME TO family_communications_previous"
            )
            self.db.execute(table + schema.split(table, 1)[1].split(";", 1)[0])
            columns = "id,patient_id,family_id,grant_revision,channel,sender_role,body,created_at"
            self.db.execute(
                f"INSERT INTO family_communications ({columns}) "
                f"SELECT {columns} FROM family_communications_previous"
            )
            self.db.execute("DROP TABLE family_communications_previous")
            self.db.execute(index + schema.split(index, 1)[1].split(";", 1)[0])

    def close(self):
        self.db.close()

    def audit(self, actor, action, target):
        self.db.execute(
            "INSERT INTO audit_logs(actor,action,target) VALUES(?,?,?)",
            (actor, action, str(target)),
        )

    def bootstrap(self, password):
        """One-time local administrator creation; unavailable once any user exists."""
        if self.db.execute("SELECT count(*) FROM users").fetchone()[0]:
            raise ValueError("Already bootstrapped")
        self._user("admin", "admin", None, password)

    def _user(self, uid, role, patient_id, password):
        if len(password) < 12:
            raise ValueError("Use at least 12 characters")
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 210000
        ).hex()
        with self.db:
            self.db.execute(
                "INSERT INTO users VALUES(?,?,?,?,?)",
                (uid, role, patient_id, salt, digest),
            )
            self.audit(
                "local-bootstrap" if role == "admin" else "admin", "create_user", uid
            )

    # Authentication and session lifetime
    def login(self, uid, password):
        if (
            not isinstance(uid, str)
            or not isinstance(password, str)
            or not uid
            or len(uid) > 200
            or len(password) > 1024
        ):
            raise ValueError("Invalid credentials")
        now = time.monotonic()
        attempts = [
            stamp for stamp in self.failed_logins.get(uid, []) if now - stamp < 300
        ]
        self.failed_logins[uid] = attempts
        if len(attempts) >= 5:
            with self.db:
                self.audit(uid, "login_throttled", "session")
            raise PermissionError("Sign-in temporarily unavailable")
        row = self.db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(row["salt"]) if row else bytes(16),
            210000,
        ).hex()
        if not row or not hmac.compare_digest(digest, row["password_hash"]):
            self.failed_logins[uid].append(now)
            with self.db:
                self.audit(uid, "login_denied", "session")
            raise PermissionError("Invalid credentials")
        token = secrets.token_urlsafe(32)
        self.sessions[token] = uid
        self.session_times[token] = (now, now)
        self.failed_logins.pop(uid, None)
        with self.db:
            self.audit(uid, "login", "session")
        return token

    def logout(self, token):
        uid = self.sessions.pop(token, None)
        self.session_times.pop(token, None)
        if uid:
            with self.db:
                self.audit(uid, "logout", "session")

    def _auth(self, token, roles, patient_id=None):
        if patient_id is not None and (
            not isinstance(patient_id, str) or not patient_id or len(patient_id) > 100
        ):
            raise ValueError("Invalid patient ID")
        uid = self.sessions.get(token)
        if uid:
            now = time.monotonic()
            created, last = self.session_times.setdefault(token, (now, now))
            if (
                now - last >= self.idle_seconds
                or now - created >= self.maximum_session_seconds
            ):
                self.sessions.pop(token, None)
                self.session_times.pop(token, None)
                with self.db:
                    self.audit(uid, "session_expired", "session")
                raise PermissionError("Session expired")
            self.session_times[token] = (created, now)
        u = self.db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        allowed = u and u["role"] in roles
        if allowed and patient_id is not None:
            allowed = (
                self.db.execute(
                    "SELECT 1 FROM patients WHERE id=?", (patient_id,)
                ).fetchone()
                is not None
            )
            if u["role"] == "patient":
                allowed = allowed and u["patient_id"] == patient_id
            if u["role"] == "staff":
                allowed = (
                    allowed
                    and self.db.execute(
                        "SELECT 1 FROM staff_assignments WHERE staff_id=? AND patient_id=?",
                        (uid, patient_id),
                    ).fetchone()
                    is not None
                )
            if u["role"] == "family":
                r = self.db.execute(
                    "SELECT granted,review_status FROM family_permissions WHERE patient_id=? AND family_id=?",
                    (patient_id, uid),
                ).fetchone()
                allowed = (
                    allowed
                    and r is not None
                    and r["granted"] == 1
                    and r["review_status"] == "approved"
                )
        if not allowed:
            with self.db:
                self.audit(
                    uid or "anonymous", "access_denied", patient_id or "operation"
                )
            raise PermissionError("Access denied")
        return uid

    def create_user(self, token, uid, role, password, patient_id=None):
        self._auth(token, ["admin"])
        if role not in ("staff", "patient", "family") or (
            role == "patient" and patient_id is None
        ):
            raise ValueError("Invalid user configuration")
        self._user(uid, role, patient_id, password)

    # Synthetic data import
    def import_sources(self, token, csv_path, content_path):
        uid = self._auth(token, ["admin"])
        data = Path(csv_path).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        rows = list(csv.DictReader(data.decode("utf-8-sig").splitlines()))
        expected = [
            r["Original header"]
            for r in csv.DictReader(
                (ROOT / "sources/Bedside_Buddy_Data_Dictionary.csv")
                .read_text()
                .splitlines()
            )
        ]
        if (
            not rows
            or list(rows[0]) != expected
            or len(expected) != 43
            or len(rows) != 100
        ):
            raise ValueError("Expected exact dictionary headers and 100 rows")
        if (
            len({r["Patient ID"] for r in rows}) != 100
            or len({r["Source Patient ID"] for r in rows}) != 100
        ):
            raise ValueError("Duplicate identifier")
        if any(
            None in r or any(v is None or not v.strip() for v in r.values())
            for r in rows
        ):
            raise ValueError("Malformed or blank cells")
        content = json.loads(Path(content_path).read_text())["content"]
        if len({x["content_id"] for x in content}) != len(content):
            raise ValueError("Duplicate content ID")
        with self.db:
            if self.db.execute(
                "SELECT 1 FROM imports WHERE sha256=?", (digest,)
            ).fetchone():
                return False
            if self.db.execute("SELECT 1 FROM patients LIMIT 1").fetchone():
                raise ValueError("Different source requires a new database")
            cur = self.db.execute(
                "INSERT INTO imports(sha256,filename) VALUES(?,?)",
                (digest, Path(csv_path).name),
            )
            for r in rows:
                self.db.execute(
                    "INSERT INTO patients VALUES(?,?,?,?,?)",
                    (
                        r["Patient ID"],
                        r["Source Patient ID"],
                        r["Patient Name "],
                        json.dumps(r),
                        cur.lastrowid,
                    ),
                )
            for x in content:
                self.db.execute(
                    "INSERT INTO content_catalog VALUES(?,?,?)",
                    (x["content_id"], x["content_type"], json.dumps(x)),
                )
            self.audit(uid, "import", digest)
        return True

    def profile(self, token, patient_id):
        uid = self._auth(token, ["admin", "staff", "patient", "family"], patient_id)
        r = self.db.execute(
            "SELECT id,name,snapshot FROM patients WHERE id=?", (patient_id,)
        ).fetchone()
        role = self.db.execute("SELECT role FROM users WHERE id=?", (uid,)).fetchone()[
            0
        ]
        with self.db:
            self.audit(uid, "read_profile", patient_id)
        # Family receives a deliberately minimal projection, never source clinical details.
        return (
            {"id": r["id"], "name": r["name"]}
            if role == "family"
            else json.loads(r["snapshot"])
        )

    ROOM_PREFERENCES = {
        "room_temperature": ("Cooler", "Warmer"),
        "room_lighting": ("Dim", "Soft lighting", "Bright"),
        "room_noise": ("Quiet", "Soft background sound"),
        "room_daylight": ("Open", "Partly open", "Closed"),
        "room_privacy": ("Open when possible", "Closed when possible"),
        "room_tv_music": ("Off", "Low volume"),
        "room_rest": ("Dim and quiet when possible", "Usual room settings"),
        "room_essentials": ("Left side", "Right side"),
    }

    def set_room_preferences(self, token, patient_id, preferences):
        uid = self._auth(token, ["patient"], patient_id)
        if (
            not isinstance(preferences, dict)
            or preferences.keys() != self.ROOM_PREFERENCES.keys()
        ):
            raise ValueError("Choose a preference for each room setting")
        for key, options in self.ROOM_PREFERENCES.items():
            if preferences[key] not in ("No preference", *options):
                raise ValueError("Choose a valid room preference")
        with self.db:
            for key, value in preferences.items():
                self._save_preference(uid, patient_id, key, value)

    def set_preference(self, token, patient_id, key, value):
        uid = self._auth(token, ["patient"], patient_id)
        if (
            key
            not in ("preferred_activity", "meal_preference", "entertainment_permission")
            or not isinstance(value, str)
            or len(value) > 200
        ):
            raise ValueError("Invalid preference")
        if key == "entertainment_permission" and value not in ("yes", "no"):
            raise ValueError("Use yes or no")
        with self.db:
            self._save_preference(uid, patient_id, key, value)

    def _save_preference(self, uid, patient_id, key, value):
        self.db.execute(
            "INSERT INTO preferences VALUES(?,?,?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(patient_id,key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP",
            (patient_id, key, value),
        )
        self.audit(uid, "set_preference", patient_id)
        self._event(uid, patient_id, "preference", {"key": key, "value": value})

    def interact(self, token, patient_id, text):
        uid = self._auth(token, ["patient"], patient_id)
        self._text(text)
        with self.db:
            cur = self.db.execute(
                "INSERT INTO interactions(patient_id,actor,text) VALUES(?,?,?)",
                (patient_id, uid, text),
            )
            self.audit(uid, "interaction", cur.lastrowid)
            self._event(uid, patient_id, "note", {"id": cur.lastrowid, "text": text})
        return cur.lastrowid

    @staticmethod
    def _text(text):
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise ValueError("Text must contain 1-4000 characters")

    # Patient requests and staff queue
    def request(self, token, patient_id, text, priority="routine"):
        uid = self._auth(token, ["patient"], patient_id)
        self._text(text)
        if priority not in ("routine", "prompt", "urgent"):
            raise ValueError("Invalid priority")
        with self.db:
            cur = self.db.execute(
                "INSERT INTO requests(patient_id,actor,text,priority) VALUES(?,?,?,?)",
                (patient_id, uid, text, priority),
            )
            self.audit(uid, "create_request", cur.lastrowid)
            self._event(
                uid,
                patient_id,
                "request",
                {"id": cur.lastrowid, "text": text, "priority": priority},
            )
        return cur.lastrowid

    def queue(self, token):
        uid = self._auth(token, ["staff", "admin"])
        with self.db:
            self.audit(uid, "read_queue", "requests")
        role = self.db.execute("SELECT role FROM users WHERE id=?", (uid,)).fetchone()[
            0
        ]
        return [
            dict(r)
            for r in self.db.execute(
                "SELECT * FROM requests WHERE ?='admin' OR patient_id IN (SELECT patient_id FROM staff_assignments WHERE staff_id=?) ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'prompt' THEN 1 ELSE 2 END,id",
                (role, uid),
            )
        ]

    def acknowledge(self, token, request_id, note, resolve=False):
        uid = self._auth(token, ["staff"])
        self._text(note)
        with self.db:
            r = self.db.execute(
                "SELECT status,patient_id FROM requests WHERE id=?", (request_id,)
            ).fetchone()
            if not r or r["status"] == "resolved":
                raise ValueError("Missing or resolved request")
            self._auth(token, ["staff"], r["patient_id"])
            self.db.execute(
                "INSERT INTO staff_acknowledgements(request_id,staff_id,note) VALUES(?,?,?)",
                (request_id, uid, note),
            )
            self.db.execute(
                "UPDATE requests SET status=? WHERE id=?",
                ("resolved" if resolve else "acknowledged", request_id),
            )
            self.audit(uid, "resolve" if resolve else "acknowledge", request_id)
            self._event(
                uid,
                r["patient_id"],
                "staff_action",
                {
                    "request_id": request_id,
                    "note": note,
                    "status": "resolved" if resolve else "acknowledged",
                },
            )

    # Consent and staff decisions
    def family_permission(self, token, patient_id, family_id, granted):
        uid = self._auth(token, ["patient"], patient_id)
        r = self.db.execute(
            "SELECT role FROM users WHERE id=?", (family_id,)
        ).fetchone()
        if not r or r[0] != "family" or type(granted) is not bool:
            raise ValueError("Invalid permission")
        with self.db:
            previous = self.db.execute(
                "SELECT * FROM family_permissions WHERE patient_id=? AND family_id=?",
                (patient_id, family_id),
            ).fetchone()
            if (
                previous
                and granted
                and previous["granted"]
                and previous["review_status"] in ("pending", "approved")
            ):
                return
            self.db.execute(
                "INSERT INTO family_permissions(patient_id,family_id,granted,review_status) VALUES(?,?,?,?) ON CONFLICT(patient_id,family_id) DO UPDATE SET granted=excluded.granted,review_status=excluded.review_status,reviewed_by=NULL,review_reason='',reviewed_at=NULL,revision=family_permissions.revision+1,updated_at=CURRENT_TIMESTAMP",
                (
                    patient_id,
                    family_id,
                    int(granted),
                    "pending" if granted else "revoked",
                ),
            )
            self.audit(
                uid, "request_family_review" if granted else "revoke_family", patient_id
            )
            self._event(
                uid,
                patient_id,
                "family_consent",
                {
                    "family_id": family_id,
                    "consent": granted,
                    "status": "pending staff review" if granted else "revoked",
                },
            )

    def review_family(self, token, patient_id, family_id, decision, reason, revision):
        uid = self._auth(token, ["staff"], patient_id)
        self._text(reason)
        if (
            decision not in ("approved", "denied", "revoked")
            or type(revision) is not int
        ):
            raise ValueError("Invalid review")
        with self.db:
            row = self.db.execute(
                "SELECT * FROM family_permissions WHERE patient_id=? AND family_id=?",
                (patient_id, family_id),
            ).fetchone()
            if not row or not row["granted"] or row["revision"] != revision:
                raise ValueError("Consent changed; refresh before reviewing")
            if row["review_status"] not in ("pending", "approved"):
                raise ValueError("A new patient request is required")
            self.db.execute(
                "UPDATE family_permissions SET review_status=?,reviewed_by=?,review_reason=?,reviewed_at=CURRENT_TIMESTAMP,revision=revision+1 WHERE patient_id=? AND family_id=?",
                (decision, uid, reason, patient_id, family_id),
            )
            self.db.execute(
                "INSERT INTO family_review_events(patient_id,family_id,reviewer,decision,reason,revision) VALUES(?,?,?,?,?,?)",
                (patient_id, family_id, uid, decision, reason, revision),
            )
            self.audit(uid, "family_" + decision, patient_id)
            self._event(
                uid,
                patient_id,
                "family_review",
                {"family_id": family_id, "decision": decision, "reason": reason},
            )

    def assign_staff(self, token, staff_id, patient_id, assigned=True):
        actor = self._auth(token, ["admin"], patient_id)
        row = self.db.execute(
            "SELECT role FROM users WHERE id=?", (staff_id,)
        ).fetchone()
        if not row or row["role"] != "staff" or type(assigned) is not bool:
            raise ValueError("Invalid staff assignment")
        with self.db:
            if assigned:
                self.db.execute(
                    "INSERT OR IGNORE INTO staff_assignments(staff_id,patient_id,assigned_by) VALUES(?,?,?)",
                    (staff_id, patient_id, actor),
                )
            else:
                self.db.execute(
                    "DELETE FROM staff_assignments WHERE staff_id=? AND patient_id=?",
                    (staff_id, patient_id),
                )
            self.audit(
                actor, "assign_staff" if assigned else "unassign_staff", patient_id
            )

    def _event(self, actor, patient_id, kind, payload):
        cur = self.db.execute(
            "INSERT INTO dashboard_events(patient_id,actor,kind,payload) VALUES(?,?,?,?)",
            (patient_id, actor, kind, json.dumps(payload)),
        )
        return cur.lastrowid

    def record_dashboard(self, token, kind, payload):
        user = self.identity(token)
        pid = user["patient_id"]
        uid = self._auth(token, ["patient"], pid)
        if kind not in (
            "chat_user",
            "chat_buddy",
            "chat_error",
            "chat_clear",
            "navigation",
            "library_search",
            "entertainment",
            "chat_mode",
        ):
            raise ValueError("Invalid activity type")
        with self.db:
            return self._event(uid, pid, kind, payload)

    def staff_patients(self, token):
        uid = self._auth(token, ["staff"])
        with self.db:
            self.audit(uid, "read_assigned_patients", "roster")
        return [
            dict(r)
            for r in self.db.execute(
                "SELECT p.id,p.name,(SELECT count(*) FROM family_permissions f WHERE f.patient_id=p.id AND f.granted=1 AND f.review_status='pending') AS pending_reviews FROM patients p JOIN staff_assignments a ON a.patient_id=p.id WHERE a.staff_id=? ORDER BY p.id",
                (uid,),
            )
        ]

    def staff_dashboard(self, token, patient_id, before=None):
        uid = self._auth(token, ["staff"], patient_id)
        if before is not None and (type(before) is not int or before < 1):
            raise ValueError("Invalid activity cursor")
        with self.db:
            self.audit(uid, "read_patient_dashboard", patient_id)
        events = [
            dict(r)
            for r in self.db.execute(
                "SELECT * FROM dashboard_events WHERE patient_id=? AND (? IS NULL OR id<?) ORDER BY id DESC LIMIT 51",
                (patient_id, before, before),
            )
        ]
        more = len(events) > 50
        events = events[:50]
        for event in events:
            event["payload"] = json.loads(event["payload"])
        return {
            "patient_id": patient_id,
            "profile": self.profile(token, patient_id),
            "preferences": dict(
                self.db.execute(
                    "SELECT key,value FROM preferences WHERE patient_id=?",
                    (patient_id,),
                ).fetchall()
            ),
            "requests": [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM requests WHERE patient_id=? ORDER BY id DESC",
                    (patient_id,),
                )
            ],
            "notes": [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM interactions WHERE patient_id=? ORDER BY id DESC",
                    (patient_id,),
                )
            ],
            "permissions": [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM family_permissions WHERE patient_id=?", (patient_id,)
                )
            ],
            "staff_actions": [
                dict(r)
                for r in self.db.execute(
                    "SELECT a.* FROM staff_acknowledgements a JOIN requests r ON r.id=a.request_id WHERE r.patient_id=? ORDER BY a.id DESC",
                    (patient_id,),
                )
            ],
            "family_reviews": [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM family_review_events WHERE patient_id=? ORDER BY id DESC",
                    (patient_id,),
                )
            ],
            "activity": events,
            "next_before": events[-1]["id"] if more else None,
        }

    def content(self, token, patient_id, kind, audience=None, *, explain=False):
        uid = self._auth(token, ["patient"], patient_id)
        permission = self.db.execute(
            "SELECT value FROM preferences WHERE patient_id=? AND key='entertainment_permission'",
            (patient_id,),
        ).fetchone()
        reason = "permission" if not permission or permission[0] != "yes" else None
        result = []
        for r in self.db.execute(
            "SELECT payload FROM content_catalog WHERE type=?", (kind,)
        ):
            x = json.loads(r[0])
            if x.get("requires_entertainment_permission"):
                if reason or audience not in x.get("audience", []):
                    continue
            result.append(x)
        with self.db:
            self.audit(uid, "read_content", kind)
        return (
            {"items": result, "reason": None if result else reason or "audience"}
            if explain
            else result
        )

    def identity(self, token):
        uid = self._auth(token, ["admin", "staff", "patient", "family"])
        return dict(
            self.db.execute(
                "SELECT id,role,patient_id FROM users WHERE id=?", (uid,)
            ).fetchone()
        )

    def patient_state(self, token):
        user = self.identity(token)
        pid = user["patient_id"]
        self._auth(token, ["patient"], pid)
        with self.db:
            self.audit(user["id"], "read_patient_state", pid)
        return {
            "profile": self.profile(token, pid),
            "preferences": dict(
                self.db.execute(
                    "SELECT key,value FROM preferences WHERE patient_id=?", (pid,)
                ).fetchall()
            ),
            "requests": [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM requests WHERE patient_id=? ORDER BY id DESC", (pid,)
                )
            ],
            "interactions": [
                dict(r)
                for r in self.db.execute(
                    "SELECT * FROM interactions WHERE patient_id=? ORDER BY id DESC",
                    (pid,),
                )
            ],
            "permissions": [
                dict(r)
                for r in self.db.execute(
                    "SELECT family_id,granted,review_status,reviewed_by,review_reason,reviewed_at,revision FROM family_permissions WHERE patient_id=?",
                    (pid,),
                )
            ],
        }

    def family_state(self, token):
        uid = self._auth(token, ["family"])
        ids = [
            r[0]
            for r in self.db.execute(
                "SELECT patient_id FROM family_permissions WHERE family_id=? AND granted=1 AND review_status='approved'",
                (uid,),
            )
        ]
        return [self.profile(token, pid) for pid in ids]

    FAMILY_CHANNELS = {
        "patient": ("mood", "meal", "patient"),
        "staff": ("care", "meal", "patient", "staff"),
        "family": ("mood", "meal", "care", "patient", "staff"),
    }
    FAMILY_MOODS = (
        "Doing well",
        "Feeling okay",
        "Tired",
        "Feeling low",
        "Could use company",
    )

    # Messages and updates scoped to current approval
    def family_communication(
        self,
        token,
        patient_id,
        family_id,
        channel=None,
        body=None,
        revision=None,
        *,
        send=False,
    ):
        if (
            not isinstance(patient_id, str)
            or not patient_id
            or not isinstance(family_id, str)
            or not family_id
        ):
            raise ValueError("Choose a patient and family connection")
        user = self.identity(token)
        role = user["role"]
        uid = self._auth(token, list(self.FAMILY_CHANNELS), patient_id)
        if role == "family" and uid != family_id:
            raise PermissionError("Access denied")
        channels = self.FAMILY_CHANNELS[role]
        if send:
            if (
                channel not in channels
                or (role == "family" and channel not in ("patient", "staff"))
                or (role == "staff" and channel == "patient")
            ):
                raise PermissionError("Access denied")
            self._text(body)
            body = body.strip()
            if channel == "mood" and body not in self.FAMILY_MOODS:
                raise ValueError("Choose a mood from the list")

        # Serialize permission checks with writes across connections so a revoked
        # grant cannot accept a message under a stale revision.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE" if send else "BEGIN")
            grant = self.db.execute(
                """SELECT revision FROM family_permissions
                   WHERE patient_id=? AND family_id=? AND granted=1 AND review_status='approved'""",
                (patient_id, family_id),
            ).fetchone()
            if not grant or (
                send and (type(revision) is not int or revision != grant["revision"])
            ):
                raise PermissionError(
                    "Family access changed. Refresh before trying again."
                )
            if (
                role == "staff"
                and not self.db.execute(
                    "SELECT 1 FROM staff_assignments WHERE staff_id=? AND patient_id=?",
                    (uid, patient_id),
                ).fetchone()
            ):
                raise PermissionError("Access denied")
            thread = (patient_id, family_id, grant["revision"])
            if send:
                self.db.execute(
                    """INSERT INTO family_communications
                       (patient_id,family_id,grant_revision,channel,sender_role,body)
                       VALUES (?,?,?,?,?,?)""",
                    (*thread, channel, role, body),
                )
                self.audit(uid, "family_post_" + channel, patient_id)
                return
            history = {}
            for name in channels:
                full_thread = role == "staff" and name in ("patient", "staff")
                limit = -1 if full_thread else 30
                rows = self.db.execute(
                    """SELECT id,sender_role,body,created_at FROM family_communications
                       WHERE patient_id=? AND family_id=? AND grant_revision=? AND channel=?
                       ORDER BY id DESC LIMIT ?""",
                    (*thread, name, limit),
                )
                history[name] = [dict(row) for row in rows]
            return {"revision": grant["revision"], "channels": history}
