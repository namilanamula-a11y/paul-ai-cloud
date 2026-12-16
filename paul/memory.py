"""Persistent memory: every job and event is stored in SQLite.

In GitHub Actions the database is uploaded as a workflow artifact, and can
optionally be committed back to the repository (see the workflow file), so
history survives between cloud runs.
"""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path


class Memory:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, command TEXT, plan TEXT, status TEXT,
                result TEXT, created_at REAL, finished_at REAL
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT,
                kind TEXT, detail TEXT, created_at REAL
            );
            """
        )
        self.conn.commit()

    def start_job(self, command: str, plan: dict) -> str:
        job_id = uuid.uuid4().hex[:12]
        self.conn.execute(
            "INSERT INTO jobs VALUES (?,?,?,?,?,?,?)",
            (job_id, command, json.dumps(plan), "running", "", time.time(), None))
        self.conn.commit()
        self.event(job_id, "started", command)
        return job_id

    def event(self, job_id: str, kind: str, detail: str) -> None:
        self.conn.execute(
            "INSERT INTO events (job_id, kind, detail, created_at) VALUES (?,?,?,?)",
            (job_id, kind, detail[:4000], time.time()))
        self.conn.commit()

    def finish_job(self, job_id: str, status: str, result: dict) -> None:
        self.conn.execute(
            "UPDATE jobs SET status=?, result=?, finished_at=? WHERE id=?",
            (status, json.dumps(result)[:20000], time.time(), job_id))
        self.conn.commit()
        self.event(job_id, status, json.dumps(result)[:1000])

    def history(self, limit: int = 20) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, command, status, created_at, finished_at FROM jobs "
            "ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_job(self, job_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None
