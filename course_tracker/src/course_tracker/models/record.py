from dataclasses import dataclass

from course_tracker.config import FAIL_GRADES, IN_PROGRESS, TERMS


@dataclass
class Record:
    """내가 수강한(수강 중인) 과목 하나."""

    name: str
    credits: int
    category: str
    taken_year: int      # 수강 연도 (예: 2020)
    term: str            # 1학기 / 여름학기 / 2학기 / 겨울학기
    grade: str = ""      # A+ ~ F, P, NP, "" (수강중)
    code: str = ""       # 교육과정 과목코드 (직접 입력한 교양 등은 빈 값)
    id: int | None = None

    @property
    def key(self) -> str:
        """재수강 판별용 키: 과목코드가 있으면 코드, 없으면 과목명."""
        return self.code or self.name.replace(" ", "")

    @property
    def sort_key(self) -> tuple[int, int]:
        return (self.taken_year, TERMS.index(self.term) if self.term in TERMS else 0)

    @property
    def semester_label(self) -> str:
        return f"{self.taken_year}년 {self.term}"

    @property
    def in_progress(self) -> bool:
        return self.grade == IN_PROGRESS

    @property
    def passed(self) -> bool:
        return not self.in_progress and self.grade not in FAIL_GRADES
