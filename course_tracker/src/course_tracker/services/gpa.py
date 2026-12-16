"""평점(GPA) 계산. 대구가톨릭대 4.5 만점, P/NP 와 수강중 과목은 제외."""

from collections import defaultdict

from course_tracker.config import GRADE_POINTS
from course_tracker.models.record import Record


def effective_records(records: list[Record]) -> list[Record]:
    """재수강한 과목은 가장 최근 기록만 남긴다."""
    latest: dict[str, Record] = {}
    for r in sorted(records, key=lambda r: r.sort_key):
        if r.in_progress and r.key in latest and latest[r.key].passed:
            # 이미 통과한 과목을 다시 듣는 중이면, 성적 나오기 전까지는 기존 기록 유지
            continue
        latest[r.key] = r
    return list(latest.values())


def calc_gpa(records: list[Record]) -> float:
    """평점평균 = Σ(평점 × 학점) / Σ학점  (A+~F 만 대상)."""
    graded = [r for r in records if r.grade in GRADE_POINTS]
    total = sum(r.credits for r in graded)
    if total == 0:
        return 0.0
    return sum(GRADE_POINTS[r.grade] * r.credits for r in graded) / total


def cumulative_gpa(records: list[Record]) -> float:
    return calc_gpa(effective_records(records))


def semester_summary(records: list[Record]) -> list[dict]:
    """학기별 묶음: [{label, records, credits, gpa}] (오래된 학기부터). 성적이 없으면 gpa=None."""
    groups: dict[tuple, list[Record]] = defaultdict(list)
    for r in records:
        groups[r.sort_key].append(r)
    result = []
    for key in sorted(groups):
        rs = groups[key]
        result.append(
            {
                "label": rs[0].semester_label,
                "records": rs,
                "credits": sum(r.credits for r in rs),
                "gpa": calc_gpa(rs) if any(r.grade in GRADE_POINTS for r in rs) else None,
            }
        )
    return result
