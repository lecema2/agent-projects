"""Bounded per-job event log. SQLite transactions keep state and terminal event atomic."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3


class ReplayExpired(ValueError):
    pass


class FutureCursor(ValueError):
    pass


def parse_cursor(value):
    if value is None:
        return 0
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,18}", value):
        raise ValueError("Invalid Last-Event-ID")
    number = int(value)
    if number > 9223372036854775807:
        raise ValueError("Invalid Last-Event-ID")
    return number


class EventJournal:
    FIELDS = {"status", "company", "current_step", "report", "error", "last_update"}
    TERMINAL = {"completed", "failed"}

    def __init__(self, path, max_events=2048, max_bytes=1048576):
        if max_events < 1 or max_bytes < 1:
            raise ValueError("Limits must be positive")
        self.path = str(path)
        self.max_events = max_events
        self.max_bytes = max_bytes
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, snapshot TEXT NOT NULL, last_seq INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS events (
                    job_id TEXT NOT NULL REFERENCES jobs(id), seq INTEGER NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY(job_id,seq));
            """)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def encode(self, payload):
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > self.max_bytes:
            raise ValueError("Event exceeds size limit")
        return encoded

    def create(self, job_id):
        if not isinstance(job_id, str) or not job_id or len(job_id) > 128:
            raise ValueError("Invalid job ID")
        with self.connection() as db:
            db.execute("INSERT OR IGNORE INTO jobs(id,snapshot) VALUES (?,?)", (job_id, '{"status":"pending"}'))
        return self.snapshot(job_id)

    def snapshot(self, job_id):
        with self.connection() as db:
            row = db.execute("SELECT snapshot FROM jobs WHERE id=?", (job_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def _append(self, db, job_id, payload):
        encoded = self.encode(payload)
        row = db.execute("SELECT last_seq FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(job_id)
        seq = row[0] + 1
        db.execute("UPDATE jobs SET last_seq=? WHERE id=?", (seq, job_id))
        db.execute("INSERT INTO events VALUES (?,?,?)", (job_id, seq, encoded))
        db.execute("DELETE FROM events WHERE job_id=? AND seq<=?", (job_id, seq - self.max_events))
        return seq

    def append(self, job_id, payload):
        # Producers cannot forge the terminal flag used by the stream protocol.
        payload = dict(payload)
        payload.pop("terminal", None)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT snapshot FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            if json.loads(row[0]).get("status") in self.TERMINAL:
                raise ValueError("Job is terminal")
            return self._append(db, job_id, payload)

    def append_many(self, job_id, payloads):
        """Batch append: one write transaction for a burst of progress events."""
        payloads = list(payloads)
        if not payloads:
            return None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT snapshot FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            if json.loads(row[0]).get("status") in self.TERMINAL:
                raise ValueError("Job is terminal")
            seq = None
            for payload in payloads:
                seq = self._append(db, job_id, payload)
            return seq

    def transition(self, job_id, changes):
        changes = {k: v for k, v in changes.items() if k in self.FIELDS}
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT snapshot FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            before = json.loads(row[0])
            state = before | changes
            if state.get("status") not in {"pending", "processing", "completed", "failed"}:
                raise ValueError("Invalid job status")
            if before.get("status") in self.TERMINAL:
                if all(k == 'last_update' or before.get(k) == v for k, v in changes.items()):
                    return before
                raise ValueError("Job is terminal")
            if state.get("status") == "completed" and not state.get("report"):
                raise ValueError("Completed job requires report")
            db.execute("UPDATE jobs SET snapshot=? WHERE id=?", (self.encode(state), job_id))
            if state.get("status") == "completed":
                event = {"type": "complete", "report": state["report"], "terminal": True}
            elif state.get("status") == "failed":
                event = {"type": "error", "error": state.get("error", "Research failed"), "terminal": True}
            else:
                event = {"type": "progress", "step": state.get("current_step", state["status"])}
            self._append(db, job_id, event)
            return state

    def read_after(self, job_id, after):
        if not isinstance(after, int) or after < 0:
            raise ValueError("Invalid event cursor")
        with self.connection() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT last_seq FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            last = row[0]
            first = max(1, last - self.max_events + 1)
            if after > last:
                raise FutureCursor("Cursor is ahead of this job")
            if after and after < first - 1:
                raise ReplayExpired("Cursor expired; fetch current report or reconnect without cursor")
            return [(seq, json.loads(payload)) for seq, payload in db.execute(
                "SELECT seq,payload FROM events WHERE job_id=? AND seq>? ORDER BY seq", (job_id, after))]
