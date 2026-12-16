"""앱 전체가 공유하는 데이터와 '변경됨' 신호."""

from PySide6.QtCore import QObject, Signal

from course_tracker.models.course import Course
from course_tracker.models.record import Record
from course_tracker.services.graduation import GraduationReport, evaluate
from course_tracker.services.repository import (
    CurriculumRepository,
    RecordRepository,
    RequirementsRepository,
)


class AppState(QObject):
    changed = Signal()  # 데이터가 바뀌면 모든 탭이 새로고침

    def __init__(self, curriculum_repo: CurriculumRepository,
                 requirements_repo: RequirementsRepository, record_repo: RecordRepository):
        super().__init__()
        self.curriculum_repo = curriculum_repo
        self.requirements_repo = requirements_repo
        self.record_repo = record_repo

        self.courses: list[Course] = curriculum_repo.load()
        self.requirements = requirements_repo.load()
        self.records: list[Record] = record_repo.all()

    @property
    def admission_year(self) -> int:
        return int(self.requirements.raw.get("admission_year", 2020))

    # ---------------- 교육과정
    def save_courses(self) -> None:
        self.curriculum_repo.save(self.courses)
        self.changed.emit()

    # ---------------- 수강기록
    def add_record(self, r: Record) -> None:
        self.record_repo.add(r)
        self._reload_records()

    def update_record(self, r: Record) -> None:
        self.record_repo.update(r)
        self._reload_records()

    def delete_record(self, record_id: int) -> None:
        self.record_repo.delete(record_id)
        self._reload_records()

    def _reload_records(self) -> None:
        self.records = self.record_repo.all()
        self.changed.emit()

    # ---------------- 졸업요건
    def save_requirements(self) -> None:
        self.requirements_repo.save(self.requirements)
        self.changed.emit()

    def cert_done(self) -> dict[str, bool]:
        return {
            c.key: self.record_repo.get_setting(f"cert:{c.key}") == "1"
            for c in self.requirements.certifications
        }

    def set_cert(self, key: str, done: bool) -> None:
        self.record_repo.set_setting(f"cert:{key}", "1" if done else "0")
        self.changed.emit()

    def report(self) -> GraduationReport:
        return evaluate(self.records, self.courses, self.requirements, self.cert_done())
