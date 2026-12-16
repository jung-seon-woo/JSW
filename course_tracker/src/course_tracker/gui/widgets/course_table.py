"""교육과정 탭: 전체 과목 표 + 필터 + 과목 편집 + 내 수강과목으로 추가."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from course_tracker.config import CATEGORIES
from course_tracker.gui.dialogs.course_dialog import CourseDialog, RecordDialog
from course_tracker.gui.state import AppState
from course_tracker.services.gpa import effective_records

HEADERS = ["학년", "학기", "과목코드", "과목명", "학점", "이수구분", "내 이수상태", "비고"]
DONE_BG = QBrush(QColor("#e3f6e5"))
ONGOING_BG = QBrush(QColor("#fff6d6"))


class CurriculumTab(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state

        # 필터 줄
        self.search = QLineEdit(placeholderText="과목명 검색")
        self.year_filter = QComboBox()
        self.year_filter.addItems(["전체 학년", "1학년", "2학년", "3학년", "4학년"])
        self.cat_filter = QComboBox()
        self.cat_filter.addItems(["전체 이수구분"] + CATEGORIES)
        self.status_filter = QComboBox()
        self.status_filter.addItems(["전체", "미이수만", "이수완료만"])
        for w in (self.year_filter, self.cat_filter, self.status_filter):
            w.currentIndexChanged.connect(self.refresh)
        self.search.textChanged.connect(self.refresh)

        filters = QHBoxLayout()
        filters.addWidget(self.search, 2)
        filters.addWidget(self.year_filter)
        filters.addWidget(self.cat_filter)
        filters.addWidget(self.status_filter)

        # 표
        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.doubleClicked.connect(self.edit_course)

        # 버튼
        btn_take = QPushButton("➕ 내 수강과목에 추가")
        btn_take.setObjectName("primary")
        btn_take.clicked.connect(self.take_course)
        btn_add = QPushButton("과목 추가")
        btn_add.clicked.connect(self.add_course)
        btn_edit = QPushButton("과목 수정")
        btn_edit.clicked.connect(self.edit_course)
        btn_del = QPushButton("과목 삭제")
        btn_del.clicked.connect(self.delete_course)
        self.summary = QLabel()

        buttons = QHBoxLayout()
        buttons.addWidget(btn_take)
        buttons.addStretch()
        buttons.addWidget(self.summary)
        buttons.addStretch()
        buttons.addWidget(btn_add)
        buttons.addWidget(btn_edit)
        buttons.addWidget(btn_del)

        layout = QVBoxLayout(self)
        layout.addLayout(filters)
        layout.addWidget(self.table)
        layout.addLayout(buttons)

        state.changed.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------ 표 그리기
    def _status_map(self) -> dict[str, str]:
        status = {}
        for r in effective_records(self.state.records):
            label = "수강중" if r.in_progress else (f"이수 ({r.grade})" if r.passed else f"재수강 필요 ({r.grade})")
            status[r.code or r.name] = label
            status[r.name] = label
        return status

    def refresh(self):
        status = self._status_map()
        text = self.search.text().strip().replace(" ", "").lower()
        year = self.year_filter.currentIndex()
        cat = self.cat_filter.currentText()
        mode = self.status_filter.currentIndex()

        rows = []
        for idx, c in enumerate(self.state.courses):
            st = status.get(c.code) or status.get(c.name, "")
            if text and text not in c.name.replace(" ", "").lower():
                continue
            if year and c.year != year:
                continue
            if cat in CATEGORIES and c.category != cat:
                continue
            if mode == 1 and st.startswith("이수"):
                continue
            if mode == 2 and not st.startswith("이수"):
                continue
            rows.append((idx, c, st))

        rows.sort(key=lambda x: (x[1].year or 9, x[1].semester or 9, x[1].code))
        self.table.setRowCount(len(rows))
        for row, (idx, c, st) in enumerate(rows):
            values = [c.year or "-", c.semester or "-", c.code, c.name, c.credits, c.category, st, c.note]
            for col, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                item.setData(Qt.UserRole, idx)
                if col in (0, 1, 4):
                    item.setTextAlignment(Qt.AlignCenter)
                if st.startswith("이수"):
                    item.setBackground(DONE_BG)
                elif st == "수강중":
                    item.setBackground(ONGOING_BG)
                self.table.setItem(row, col, item)

        done = sum(1 for _, _, st in rows if st.startswith("이수"))
        self.summary.setText(f"표시 {len(rows)}과목 · 이수 {done}과목")

    def _selected_index(self) -> int | None:
        items = self.table.selectedItems()
        if not items:
            QMessageBox.information(self, "알림", "표에서 과목을 먼저 선택하세요.")
            return None
        return items[0].data(Qt.UserRole)

    # ------------------------------------------------------------ 동작
    def take_course(self):
        idx = self._selected_index()
        if idx is None:
            return
        dlg = RecordDialog(self, course=self.state.courses[idx], admission_year=self.state.admission_year)
        if dlg.exec():
            self.state.add_record(dlg.value())

    def add_course(self):
        dlg = CourseDialog(self)
        if dlg.exec():
            self.state.courses.append(dlg.value())
            self.state.save_courses()

    def edit_course(self, *_):
        idx = self._selected_index()
        if idx is None:
            return
        dlg = CourseDialog(self, self.state.courses[idx])
        if dlg.exec():
            self.state.courses[idx] = dlg.value()
            self.state.save_courses()

    def delete_course(self):
        idx = self._selected_index()
        if idx is None:
            return
        c = self.state.courses[idx]
        if QMessageBox.question(self, "삭제 확인", f"교육과정에서 '{c.name}' 과목을 삭제할까요?") == QMessageBox.Yes:
            del self.state.courses[idx]
            self.state.save_courses()
