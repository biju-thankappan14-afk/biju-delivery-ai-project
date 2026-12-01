import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "deliverypilot.db"

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, client TEXT, objective TEXT,
            start_date TEXT, end_date TEXT,
            status TEXT DEFAULT 'Active', health TEXT DEFAULT 'Green',
            progress INTEGER DEFAULT 0, created_at TEXT
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL, filename TEXT NOT NULL,
            content TEXT NOT NULL, created_at TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS meeting_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider TEXT NOT NULL, organizer TEXT NOT NULL, title TEXT NOT NULL,
            agenda TEXT, attendees TEXT NOT NULL, room_email TEXT,
            start_iso TEXT NOT NULL, end_iso TEXT NOT NULL, timezone_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending approval', external_event_id TEXT,
            external_event_link TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")

def create_project(name, client, objective, start_date, end_date):
    with connect() as con:
        cur = con.execute(
            "INSERT INTO projects(name,client,objective,start_date,end_date,created_at) VALUES(?,?,?,?,?,?)",
            (name,client,objective,start_date,end_date,datetime.utcnow().isoformat())
        )
        return cur.lastrowid

def list_projects():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()]

def get_project(project_id):
    with connect() as con:
        row = con.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        return dict(row) if row else None

def update_project(project_id, **kwargs):
    allowed = {"status","health","progress"}
    fields = {k:v for k,v in kwargs.items() if k in allowed}
    if not fields:
        return
    clause = ", ".join(f"{k}=?" for k in fields)
    with connect() as con:
        con.execute(f"UPDATE projects SET {clause} WHERE id=?", (*fields.values(), project_id))

def save_document(project_id, filename, content):
    with connect() as con:
        con.execute("INSERT INTO documents(project_id,filename,content,created_at) VALUES(?,?,?,?)",
                    (project_id,filename,content,datetime.utcnow().isoformat()))

def get_documents(project_id):
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT filename,content FROM documents WHERE project_id=? ORDER BY id DESC", (project_id,)
        ).fetchall()]


def create_meeting_request(provider, organizer, title, agenda, attendees, room_email, start_iso, end_iso, timezone_name):
    now = datetime.utcnow().isoformat()
    with connect() as con:
        cur = con.execute("""INSERT INTO meeting_requests
            (provider,organizer,title,agenda,attendees,room_email,start_iso,end_iso,timezone_name,status,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,'Pending approval',?,?)""",
            (provider, organizer, title, agenda, attendees, room_email, start_iso, end_iso, timezone_name, now, now))
        return cur.lastrowid


def list_meeting_requests():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM meeting_requests ORDER BY id DESC").fetchall()]


def update_meeting_request(meeting_id, **kwargs):
    allowed = {k: v for k, v in kwargs.items() if k in {'status','external_event_id','external_event_link'}}
    if not allowed:
        return
    allowed['updated_at'] = datetime.utcnow().isoformat()
    clause = ', '.join(f"{k}=?" for k in allowed)
    with connect() as con:
        con.execute(f"UPDATE meeting_requests SET {clause} WHERE id=?", (*allowed.values(), meeting_id))
