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


def save_report(project_id, report_type, reporting_period, content, status="Pending review"):
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            report_type TEXT NOT NULL,
            reporting_period TEXT,
            content TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending review',
            created_at TEXT,
            reviewed_at TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id)
        )""")
        cur = con.execute(
            "INSERT INTO reports(project_id,report_type,reporting_period,content,status,created_at) VALUES(?,?,?,?,?,?)",
            (project_id, report_type, reporting_period, content, status, datetime.utcnow().isoformat())
        )
        return cur.lastrowid


def list_reports(project_id):
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            report_type TEXT NOT NULL,
            reporting_period TEXT,
            content TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending review',
            created_at TEXT,
            reviewed_at TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id)
        )""")
        return [dict(r) for r in con.execute(
            "SELECT * FROM reports WHERE project_id=? ORDER BY id DESC", (project_id,)
        ).fetchall()]


def update_report_status(report_id, status):
    if status not in {"Pending review", "Approved", "Rejected"}:
        raise ValueError("Invalid report status")
    with connect() as con:
        con.execute("UPDATE reports SET status=?, reviewed_at=? WHERE id=?",
                    (status, datetime.utcnow().isoformat(), report_id))


def update_report_content(report_id, content):
    with connect() as con:
        con.execute("UPDATE reports SET content=?, status='Pending review', reviewed_at=NULL WHERE id=?",
                    (content, report_id))
