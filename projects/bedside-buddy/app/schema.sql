PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS imports(id INTEGER PRIMARY KEY, sha256 TEXT UNIQUE NOT NULL, filename TEXT NOT NULL, imported_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS patients(id TEXT PRIMARY KEY, source_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL, snapshot TEXT NOT NULL, import_id INTEGER NOT NULL REFERENCES imports(id));
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('admin','staff','patient','family')), patient_id TEXT REFERENCES patients(id), salt TEXT NOT NULL, password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS interactions(id INTEGER PRIMARY KEY, patient_id TEXT NOT NULL REFERENCES patients(id), actor TEXT NOT NULL REFERENCES users(id), text TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS preferences(patient_id TEXT REFERENCES patients(id), key TEXT, value TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(patient_id,key));
CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, patient_id TEXT NOT NULL REFERENCES patients(id), actor TEXT NOT NULL REFERENCES users(id), text TEXT NOT NULL, priority TEXT NOT NULL CHECK(priority IN ('routine','prompt','urgent')), status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','acknowledged','resolved')), created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS staff_acknowledgements(id INTEGER PRIMARY KEY, request_id INTEGER NOT NULL REFERENCES requests(id), staff_id TEXT NOT NULL REFERENCES users(id), note TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS family_permissions(patient_id TEXT REFERENCES patients(id), family_id TEXT REFERENCES users(id), granted INTEGER NOT NULL CHECK(granted IN (0,1)), updated_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(patient_id,family_id));
CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS content_catalog(id TEXT PRIMARY KEY, type TEXT NOT NULL, payload TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS staff_assignments(staff_id TEXT NOT NULL REFERENCES users(id), patient_id TEXT NOT NULL REFERENCES patients(id), assigned_by TEXT NOT NULL REFERENCES users(id), assigned_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(staff_id,patient_id));
CREATE TABLE IF NOT EXISTS family_review_events(id INTEGER PRIMARY KEY, patient_id TEXT NOT NULL REFERENCES patients(id), family_id TEXT NOT NULL REFERENCES users(id), reviewer TEXT NOT NULL REFERENCES users(id), decision TEXT NOT NULL, reason TEXT NOT NULL, revision INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS dashboard_events(id INTEGER PRIMARY KEY, patient_id TEXT NOT NULL REFERENCES patients(id), actor TEXT NOT NULL REFERENCES users(id), kind TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS dashboard_events_patient ON dashboard_events(patient_id,id);

CREATE TABLE IF NOT EXISTS family_communications (
    id INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL REFERENCES patients(id),
    family_id TEXT NOT NULL REFERENCES users(id),
    grant_revision INTEGER NOT NULL,
    channel TEXT NOT NULL CHECK(channel IN ('mood','care','meal','patient','staff')),
    sender_role TEXT NOT NULL CHECK(sender_role IN ('patient','staff','family')),
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS family_communications_thread
ON family_communications(patient_id,family_id,grant_revision,channel,id);
