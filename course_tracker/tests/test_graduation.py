from course_tracker.models.course import Course
from course_tracker.models.record import Record
from course_tracker.models.requirement import Certification, CreditRule, RequiredItem, Requirements
from course_tracker.services.graduation import evaluate


def make_req():
    return Requirements(
        total_credits=12,
        total_verified=True,
        credit_rules=[CreditRule("major", "전공", ["전공필수", "전공선택"], 6, True)],
        required_liberal=[RequiredItem("외국어", ["영어"], 4, True)],
        certifications=[Certification("volunteer", "봉사", True)],
    )


def rec(name, credits, category, grade="A", code="", year=2020):
    return Record(name=name, credits=credits, category=category, taken_year=year,
                  term="1학기", grade=grade, code=code)


CURRICULUM = [
    Course("M1", "자료구조", 3, "전공필수", 2, 1),
    Course("M2", "알고리즘", 3, "전공선택", 2, 2),
]


def test_not_graduable_when_missing():
    rep = evaluate([rec("자료구조", 3, "전공필수", code="M1")], CURRICULUM, make_req())
    assert rep.total.earned == 3 and rep.total.remaining == 9
    assert not rep.rules[0].done
    assert not rep.liberal_items[0].done
    assert rep.missing_major_required == []
    assert not rep.graduable


def test_major_required_missing_detected():
    rep = evaluate([], CURRICULUM, make_req())
    assert [c.name for c in rep.missing_major_required] == ["자료구조"]


def test_failed_course_not_counted():
    rep = evaluate([rec("자료구조", 3, "전공필수", grade="F", code="M1")], CURRICULUM, make_req())
    assert rep.total.earned == 0
    assert len(rep.missing_major_required) == 1


def test_in_progress_shown_separately():
    rep = evaluate([rec("알고리즘", 3, "전공선택", grade="", code="M2")], CURRICULUM, make_req())
    assert rep.total.earned == 0 and rep.total.in_progress == 3


def test_graduable():
    records = [
        rec("자료구조", 3, "전공필수", code="M1"),
        rec("알고리즘", 3, "전공선택", code="M2"),
        rec("대학영어 1", 2, "교양필수"),
        rec("대학영어 2", 2, "교양필수"),
        rec("심리학의이해", 2, "교양선택"),
    ]
    rep = evaluate(records, CURRICULUM, make_req(), {"volunteer": True})
    assert rep.liberal_items[0].matched == ["대학영어 1", "대학영어 2"]
    assert rep.graduable
    rep2 = evaluate(records, CURRICULUM, make_req(), {"volunteer": False})
    assert not rep2.graduable
