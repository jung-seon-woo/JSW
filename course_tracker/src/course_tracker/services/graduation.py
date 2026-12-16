"""졸업요건 충족 여부 계산 (GUI 와 무관한 순수 로직)."""

from dataclasses import dataclass, field

from course_tracker.models.course import Course
from course_tracker.models.record import Record
from course_tracker.models.requirement import Requirements, RequiredItem
from course_tracker.services.gpa import cumulative_gpa, effective_records


@dataclass
class Progress:
    label: str
    earned: int          # 취득 학점 (성적 확정 + 통과)
    in_progress: int     # 수강 중 학점
    required: int
    verified: bool = True
    note: str = ""

    @property
    def done(self) -> bool:
        return self.earned >= self.required

    @property
    def remaining(self) -> int:
        return max(0, self.required - self.earned)


@dataclass
class ItemProgress:
    item: RequiredItem
    earned: int
    matched: list[str] = field(default_factory=list)  # 인정된 과목명

    @property
    def done(self) -> bool:
        return self.earned >= self.item.min_credits


@dataclass
class GraduationReport:
    total: Progress
    rules: list[Progress]
    liberal_items: list[ItemProgress]
    missing_major_required: list[Course]
    gpa: float
    certifications_done: dict[str, bool]

    @property
    def graduable(self) -> bool:
        return (
            self.total.done
            and all(p.done for p in self.rules)
            and all(i.done for i in self.liberal_items)
            and not self.missing_major_required
            and all(self.certifications_done.values())
        )


def _credits(records: list[Record], categories=None) -> tuple[int, int]:
    """(취득학점, 수강중학점)"""
    rs = [r for r in records if categories is None or r.category in categories]
    earned = sum(r.credits for r in rs if r.passed)
    ongoing = sum(r.credits for r in rs if r.in_progress)
    return earned, ongoing


def _normalize(s: str) -> str:
    return s.replace(" ", "").lower()


def evaluate(
    records: list[Record],
    curriculum: list[Course],
    req: Requirements,
    certifications_done: dict[str, bool] | None = None,
) -> GraduationReport:
    eff = effective_records(records)

    earned, ongoing = _credits(eff)
    total = Progress("총 이수학점", earned, ongoing, req.total_credits, req.total_verified)

    rules = []
    for rule in req.credit_rules:
        e, o = _credits(eff, rule.categories)
        rules.append(Progress(rule.label, e, o, rule.min_credits, rule.verified, rule.note))

    passed = [r for r in eff if r.passed]
    items = []
    for item in req.required_liberal:
        kws = [_normalize(k) for k in item.keywords]
        matched = [r for r in passed if any(k in _normalize(r.name) for k in kws)]
        items.append(ItemProgress(item, sum(r.credits for r in matched), [r.name for r in matched]))

    passed_keys = {r.key for r in passed} | {_normalize(r.name) for r in passed}
    missing = [
        c for c in curriculum
        if c.category == "전공필수"
        and c.code not in passed_keys
        and _normalize(c.name) not in passed_keys
    ]

    certs = {c.key: bool((certifications_done or {}).get(c.key)) for c in req.certifications}

    return GraduationReport(total, rules, items, missing, cumulative_gpa(records), certs)
