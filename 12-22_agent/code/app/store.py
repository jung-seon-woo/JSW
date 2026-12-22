"""대화와 메모를 SQLite에 저장한다."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path


class Store:
    def __init__(self, path: Path | str):
        self._path = str(path)
        with closing(self._db()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS messages"
                       "(id INTEGER PRIMARY KEY, session TEXT NOT NULL, body TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS messages_session ON messages(session, id)")
            db.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, text TEXT NOT NULL,"
                       " created TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))")

    def _db(self):
        return sqlite3.connect(self._path)

    def history(self, session: str, limit: int | None = None) -> list[dict]:
        with closing(self._db()) as db:
            rows = db.execute("SELECT body FROM messages WHERE session=? ORDER BY id DESC LIMIT ?",
                              (session, limit or -1)).fetchall()
        messages = [json.loads(r[0]) for r in reversed(rows)]
        # 잘린 앞부분이 도구 결과로 시작하면 API가 거부하므로 사용자 메시지부터 시작한다
        while messages and messages[0]["role"] != "user":
            messages.pop(0)
        return messages

    def append(self, session: str, messages: list[dict]) -> None:
        with closing(self._db()) as db, db:
            db.executemany("INSERT INTO messages(session, body) VALUES(?, ?)",
                           [(session, json.dumps(m, ensure_ascii=False)) for m in messages])

    def add_note(self, text: str) -> int:
        with closing(self._db()) as db, db:
            return db.execute("INSERT INTO notes(text) VALUES(?)", (text,)).lastrowid

    def find_notes(self, query: str) -> list[dict]:
        with closing(self._db()) as db:
            rows = db.execute("SELECT id, text, created FROM notes WHERE instr(lower(text), lower(?)) > 0"
                              " ORDER BY id DESC LIMIT 20", (query,)).fetchall()
        return [{"id": r[0], "text": r[1], "created": r[2]} for r in rows]
