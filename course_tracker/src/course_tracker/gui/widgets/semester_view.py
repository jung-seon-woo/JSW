"""내 수강과목 탭: 학기별 트리 + 학기/누적 평점."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from course_tracker.gui.dialogs.course_dialog import RecordDialog
from course_tracker.gui.state import AppState
from course_tracker.services.gpa import cumulative_gpa, effective_records, semester_summary

HEADERS = ["학기 / 과목명", "과목코드", "이수구분", "학점", "성적"]


class RecordsTab(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state

        self.stats = QLabel()
        self.stats.setObjectName("stats")

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(HEADERS)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.itemDoubleClicked.connect(self.edit_record)

        btn_add = QPushButton("➕ 직접 추가 (교양 등)")
        btn_add.setObjectName("primary")
        btn_add.clicked.connect(self.add_record)
        btn_edit = QPushButton("수정 / 성적 입력")
        btn_edit.clicked.connect(self.edit_record)
        btn_del = QPushButton("삭제")
        btn_del.clicked.connect(self.delete_record)
        hint = QLabel("전공 과목은 [교육과정] 탭에서 골라 추가하면 편합니다. 같은 과목을 다시 추가하면 재수강으로 처리돼요.")
        hint.setObjectName("hint")

        buttons = QHBoxLayout()
        buttons.addWidget(btn_add)
        buttons.addWidget(btn_edit)
        buttons.addWidget(btn_del)
        buttons.addStretch()

        layout = QVBoxLayout(self)
        layout.addWidget(self.stats)
        layout.addWidget(self.tree)
        layout.addLayout(buttons)
        layout.addWidget(hint)

        state.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        records = self.state.records
        eff_ids = {r.id for r in effective_records(records)}
        self.tree.clear()
        bold = QFont()
        bold.setBold(True)

        for sem in semester_summary(records):
            parent = QTreeWidgetItem(
                [sem["label"], "", "", f"{sem['credits']}학점", f"평점 {sem['gpa']:.2f}" if sem["gpa"] is not None else "평점 -"]
            )
            for col in range(len(HEADERS)):
                parent.setFont(col, bold)
            self.tree.addTopLevelItem(parent)
            for r in sem["records"]:
                grade = r.grade or "수강중"
                name = r.name if r.id in eff_ids else f"{r.name}  (재수강 전 기록 · 미반영)"
                child = QTreeWidgetItem([name, r.code, r.category, str(r.credits), grade])
                child.setData(0, Qt.UserRole, r.id)
                child.setTextAlignment(3, Qt.AlignCenter)
                child.setTextAlignment(4, Qt.AlignCenter)
                if r.id not in eff_ids:
                    for col in range(len(HEADERS)):
                        child.setForeground(col, QBrush(QColor("#999")))
                elif r.grade in ("F", "NP"):
                    child.setForeground(4, QBrush(QColor("#c62828")))
                parent.addChild(child)
            parent.setExpanded(True)

        eff = effective_records(records)
        earned = sum(r.credits for r in eff if r.passed)
        ongoing = sum(r.credits for r in eff if r.in_progress)
        self.stats.setText(
            f"누적 평점  <b>{cumulative_gpa(records):.2f}</b> / 4.5"
            f"&nbsp;&nbsp;|&nbsp;&nbsp;취득 학점  <b>{earned}</b>"
            f"&nbsp;&nbsp;|&nbsp;&nbsp;수강중  <b>{ongoing}</b>학점"
            f"&nbsp;&nbsp;|&nbsp;&nbsp;기록 {len(records)}건"
        )

    def _selected_record(self):
        item = self.tree.currentItem()
        rid = item.data(0, Qt.UserRole) if item else None
        if rid is None:
            QMessageBox.information(self, "알림", "과목(학기 제목이 아닌 과목 줄)을 선택하세요.")
            return None
        return next(r for r in self.state.records if r.id == rid)

    def add_record(self):
        dlg = RecordDialog(self, admission_year=self.state.admission_year)
        dlg.category.setCurrentText("교양선택")
        if dlg.exec():
            self.state.add_record(dlg.value())

    def edit_record(self, *_):
        r = self._selected_record()
        if r is None:
            return
        dlg = RecordDialog(self, record=r)
        if dlg.exec():
            self.state.update_record(dlg.value())

    def delete_record(self):
        r = self._selected_record()
        if r is None:
            return
        if QMessageBox.question(self, "삭제 확인", f"'{r.semester_label} {r.name}' 기록을 삭제할까요?") == QMessageBox.Yes:
            self.state.delete_record(r.id)
