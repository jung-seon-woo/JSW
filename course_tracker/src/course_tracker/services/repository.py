"""데이터 저장소: 교육과정·졸업요건은 JSON, 내 수강기록은 SQLite."""

import json
import sqlite3
from pathlib import Path

from course_tracker.models.course import Course
from course_tracker.models.record import Record
from course_tracker.models.requirement import Requirements


# ---------------------------------------------------------------- JSON
class CurriculumRepository:
    def __init__(self, path: Path):
        self.path = path
        self.meta: dict = {}

    def load(self) -> list[Course]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.meta = {k: v for k, v in data.items() if k != "courses"}
        return [Course.from_dict(c) for c in data["courses"]]

    def save(self, courses: list[Course]) -> None:
        data = dict(self.meta)
        data["courses"] = [c.to_dict() for c in courses]
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class RequirementsRepository:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> Requirements:
        return Requirements.from_dict(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self, req: Requirements) -> None:
        self.path.write_text(
            json.dumps(req.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )


# ---------------------------------------------------------------- SQLite
SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL DEFAULT '',
    name        TEXT NOT NULL,
    credits     INTEGER NOT NULL,
    category    TEXT NOT NULL,
    taken_year  INTEGER NOT NULL,
    term        TEXT NOT NULL,
    grade       TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

FIELDS = ("code", "name", "credits", "category", "taken_year", "term", "grade")


class RecordRepository:
    def __init__(self, path: Path | str):
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def all(self) -> list[Record]:
        rows = self.conn.execute("SELECT * FROM records").fetchall()
        records = [Record(**dict(r)) for r in rows]
        return sorted(records, key=lambda r: (r.sort_key, r.name))

    def add(self, r: Record) -> int:
        cur = self.conn.execute(
            f"INSERT INTO records ({', '.join(FIELDS)}) VALUES ({', '.join('?' * len(FIELDS))})",
            [getattr(r, f) for f in FIELDS],
        )
        self.conn.commit()
        r.id = cur.lastrowid
        return r.id

    def update(self, r: Record) -> None:
        sets = ", ".join(f"{f} = ?" for f in FIELDS)
        self.conn.execute(
            f"UPDATE records SET {sets} WHERE id = ?", [getattr(r, f) for f in FIELDS] + [r.id]
        )
        self.conn.commit()

    def delete(self, record_id: int) -> None:
        self.conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
        self.conn.commit()

    # 졸업인증 체크박스 등 간단한 설정값
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        self.conn.commit()
