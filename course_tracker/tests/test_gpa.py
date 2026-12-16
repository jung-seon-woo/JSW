from course_tracker.models.record import Record
from course_tracker.services.gpa import calc_gpa, cumulative_gpa, effective_records, semester_summary


def rec(name, credits, grade, year=2020, term="1학기", code=""):
    return Record(name=name, credits=credits, category="전공선택", taken_year=year,
                  term=term, grade=grade, code=code)


def test_basic_gpa():
    rs = [rec("A", 3, "A+"), rec("B", 3, "B")]
    assert calc_gpa(rs) == (4.5 * 3 + 3.0 * 3) / 6


def test_pass_fail_and_in_progress_excluded():
    rs = [rec("A", 3, "A"), rec("봉사", 1, "P"), rec("수강중", 3, "")]
    assert calc_gpa(rs) == 4.0


def test_f_counts_as_zero():
    rs = [rec("A", 3, "A"), rec("B", 3, "F")]
    assert calc_gpa(rs) == 2.0


def test_retake_uses_latest_record():
    rs = [
        rec("자료구조", 3, "F", 2020, "1학기", code="X1"),
        rec("자료구조", 3, "A", 2021, "1학기", code="X1"),
    ]
    eff = effective_records(rs)
    assert len(eff) == 1 and eff[0].grade == "A"
    assert cumulative_gpa(rs) == 4.0


def test_retake_in_progress_keeps_old_passed_record():
    rs = [rec("자료구조", 3, "C", 2020, code="X1"), rec("자료구조", 3, "", 2021, code="X1")]
    assert effective_records(rs)[0].grade == "C"


def test_semester_order_and_gpa():
    rs = [rec("b", 3, "B", 2020, "2학기"), rec("a", 3, "A", 2020, "1학기"), rec("s", 3, "A+", 2020, "여름학기")]
    labels = [s["label"] for s in semester_summary(rs)]
    assert labels == ["2020년 1학기", "2020년 여름학기", "2020년 2학기"]


def test_semester_without_grades_has_no_gpa():
    assert semester_summary([rec("a", 3, "")])[0]["gpa"] is None
