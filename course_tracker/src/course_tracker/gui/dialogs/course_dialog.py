"""과목 추가/수정 다이얼로그 2종.

- CourseDialog : 교육과정 과목 (코드, 이름, 학점, 이수구분, 권장 학년/학기)
- RecordDialog : 내 수강기록 (수강 연도, 학기, 성적)
"""

from datetime import date

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QSpinBox,
)

from course_tracker.config import CATEGORIES, GRADES, TERMS
from course_tracker.models.course import Course
from course_tracker.models.record import Record


def _buttons(dialog: QDialog) -> QDialogButtonBox:
    box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    box.button(QDialogButtonBox.Ok).setText("저장")
    box.button(QDialogButtonBox.Cancel).setText("취소")
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


class CourseDialog(QDialog):
    def __init__(self, parent=None, course: Course | None = None):
        super().__init__(parent)
        self.setWindowTitle("교육과정 과목 수정" if course else "교육과정 과목 추가")
        self.setMinimumWidth(360)

        self.code = QLineEdit()
        self.name = QLineEdit()
        self.credits = QSpinBox(minimum=0, maximum=30, value=3)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.year = QSpinBox(minimum=0, maximum=4, value=1, specialValueText="-")
        self.semester = QSpinBox(minimum=0, maximum=2, value=1, specialValueText="-")
        self.note = QLineEdit()

        form = QFormLayout(self)
        form.addRow("과목코드", self.code)
        form.addRow("과목명 *", self.name)
        form.addRow("학점", self.credits)
        form.addRow("이수구분", self.category)
        form.addRow("권장 학년", self.year)
        form.addRow("권장 학기", self.semester)
        form.addRow("비고", self.note)
        form.addRow(_buttons(self))

        if course:
            self.code.setText(course.code)
            self.name.setText(course.name)
            self.credits.setValue(course.credits)
            self.category.setCurrentText(course.category)
            self.year.setValue(course.year or 0)
            self.semester.setValue(course.semester or 0)
            self.note.setText(course.note)

    def accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "입력 오류", "과목명을 입력하세요.")
            return
        super().accept()

    def value(self) -> Course:
        return Course(
            code=self.code.text().strip(),
            name=self.name.text().strip(),
            credits=self.credits.value(),
            category=self.category.currentText(),
            year=self.year.value() or None,
            semester=self.semester.value() or None,
            note=self.note.text().strip(),
        )


class RecordDialog(QDialog):
    def __init__(self, parent=None, record: Record | None = None, course: Course | None = None,
                 admission_year: int = 2020):
        super().__init__(parent)
        self.setWindowTitle("수강기록 수정" if record and record.id else "수강기록 추가")
        self.setMinimumWidth(360)
        self._id = record.id if record else None

        self.code = QLineEdit()
        self.name = QLineEdit()
        self.credits = QSpinBox(minimum=0, maximum=30, value=3)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.year = QSpinBox(minimum=2000, maximum=2100, value=date.today().year)
        self.term = QComboBox()
        self.term.addItems(TERMS)
        self.grade = QComboBox()
        for g in GRADES:
            self.grade.addItem(g if g else "수강중 (성적 없음)", g)

        form = QFormLayout(self)
        form.addRow("과목명 *", self.name)
        form.addRow("과목코드", self.code)
        form.addRow("학점", self.credits)
        form.addRow("이수구분", self.category)
        form.addRow("수강 연도", self.year)
        form.addRow("학기", self.term)
        form.addRow("성적", self.grade)
        form.addRow(_buttons(self))

        if course:  # 교육과정에서 골라서 추가하는 경우: 권장 학년/학기로 연도 추정
            self.code.setText(course.code)
            self.name.setText(course.name)
            self.credits.setValue(course.credits)
            self.category.setCurrentText(course.category)
            if course.year:
                self.year.setValue(admission_year + course.year - 1)
            if course.semester:
                self.term.setCurrentText(f"{course.semester}학기")
        if record:
            self.code.setText(record.code)
            self.name.setText(record.name)
            self.credits.setValue(record.credits)
            self.category.setCurrentText(record.category)
            self.year.setValue(record.taken_year)
            self.term.setCurrentText(record.term)
            self.grade.setCurrentIndex(max(0, self.grade.findData(record.grade)))

    def accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "입력 오류", "과목명을 입력하세요.")
            return
        super().accept()

    def value(self) -> Record:
        return Record(
            id=self._id,
            code=self.code.text().strip(),
            name=self.name.text().strip(),
            credits=self.credits.value(),
            category=self.category.currentText(),
            taken_year=self.year.value(),
            term=self.term.currentText(),
            grade=self.grade.currentData(),
        )
