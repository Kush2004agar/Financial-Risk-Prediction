from __future__ import annotations

import json
import sqlite3
from pathlib import Path


class SessionStore:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            'CREATE TABLE IF NOT EXISTS sessions ('
            'session_id TEXT PRIMARY KEY, '
            'rolling_summary TEXT NOT NULL DEFAULT "", '
            'turn_count INTEGER NOT NULL DEFAULT 0, '
            'recent_turns_json TEXT NOT NULL DEFAULT "[]"'
            ')'
        )
        self.conn.commit()

    def get(self, session_id: str) -> dict:
        row = self.conn.execute(
            'SELECT rolling_summary, turn_count, recent_turns_json FROM sessions WHERE session_id=?',
            (session_id,),
        ).fetchone()
        if not row:
            self.conn.execute('INSERT INTO sessions(session_id) VALUES(?)', (session_id,))
            self.conn.commit()
            return {'rolling_summary': '', 'turn_count': 0, 'recent_turns': []}
        return {'rolling_summary': row[0], 'turn_count': row[1], 'recent_turns': json.loads(row[2])}

    def update(self, session_id: str, rolling_summary: str, turn_count: int, recent_turns: list[dict]) -> None:
        self.conn.execute(
            'UPDATE sessions SET rolling_summary=?, turn_count=?, recent_turns_json=? WHERE session_id=?',
            (rolling_summary, turn_count, json.dumps(recent_turns), session_id),
        )
        self.conn.commit()
