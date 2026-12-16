"""설정 탭: 졸업요건 값(임시값)을 공식 자료에 맞게 고치는 화면."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from course_tracker.gui.state import AppState
from course_tracker.models.requirement import RequiredItem


class RequirementsEditor(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state

        # 학점 요건
        credit_box = QGroupBox("학점 요건 (체크 = 공식 자료로 확인함)")
        self.form = QFormLayout(credit_box)

        # 필수 교양
        liberal_box = QGroupBox("필수 교양 (과목명에 키워드가 들어가면 인정, 키워드는 쉼표로 구분)")
        self.liberal_table = QTableWidget(0, 4)
        self.liberal_table.setHorizontalHeaderLabels(["항목", "키워드", "필요 학점", "확인됨(Y/N)"])
        self.liberal_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.liberal_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.liberal_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        btn_add = QPushButton("항목 추가")
        btn_add.clicked.connect(lambda: self._add_liberal_row(RequiredItem("새 항목", [], 2)))
        btn_del = QPushButton("선택 항목 삭제")
        btn_del.clicked.connect(lambda: self.liberal_table.removeRow(self.liberal_table.currentRow()))
        lb = QVBoxLayout(liberal_box)
        lb.addWidget(self.liberal_table)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        row.addStretch()
        lb.addLayout(row)

        # 출처 / 문의 / 성적 규정 (가로 3칸)
        raw = state.requirements.raw
        blocks = [
            ("출처", "<br>".join(f'<a href="{u}">{u}</a>' for u in raw.get("sources", []))),
            ("문의", "<br>".join(raw.get("contacts", []))),
            ("성적 규정", "<br>".join(raw.get("grading", {}).get("notes", []))),
        ]
        info = QHBoxLayout()
        for title, body in blocks:
            lbl = QLabel(f"<b>{title}</b><br>{body}")
            lbl.setOpenExternalLinks(True)
            lbl.setWordWrap(True)
            lbl.setAlignment(Qt.AlignTop)
            info.addWidget(lbl, 1)

        btn_save = QPushButton("💾 저장")
        btn_save.setObjectName("primary")
        btn_save.clicked.connect(self.save)
        btn_reset = QPushButton("되돌리기")
        btn_reset.clicked.connect(self.load)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(btn_reset)
        bottom.addWidget(btn_save)

        self.curriculum_check = QCheckBox("교육과정 데이터(과목·학점·이수구분)를 공식 자료로 확인 완료")
        self.curriculum_check.setChecked(bool(state.curriculum_repo.meta.get("verified")))

        layout = QVBoxLayout(self)
        layout.addWidget(self.curriculum_check)
        layout.addWidget(credit_box)
        layout.addWidget(liberal_box, 1)
        layout.addLayout(info)
        layout.addLayout(bottom)
        self.load()

    def _spin_row(self, label: str, value: int, verified: bool):
        spin = QSpinBox(minimum=0, maximum=300, value=value, suffix=" 학점")
        check = QCheckBox("확인됨")
        check.setChecked(verified)
        box = QHBoxLayout()
        box.addWidget(spin)
        box.addWidget(check)
        box.addStretch()
        self.form.addRow(label, box)
        return spin, check

    def _add_liberal_row(self, item: RequiredItem):
        r = self.liberal_table.rowCount()
        self.liberal_table.insertRow(r)
        for col, v in enumerate([item.label, ", ".join(item.keywords), str(item.min_credits),
                                 "Y" if item.verified else "N"]):
            self.liberal_table.setItem(r, col, QTableWidgetItem(v))
        # note 는 표에 없으므로 행에 보관
        self.liberal_table.item(r, 0).setData(256, item.note)

    def load(self):
        req = self.state.requirements
        while self.form.rowCount():
            self.form.removeRow(0)
        self.total = self._spin_row("총 졸업학점", req.total_credits, req.total_verified)
        self.rules = [self._spin_row(rule.label, rule.min_credits, rule.verified) for rule in req.credit_rules]

        self.liberal_table.setRowCount(0)
        for item in req.required_liberal:
            self._add_liberal_row(item)

    def save(self):
        req = self.state.requirements
        req.total_credits = self.total[0].value()
        req.total_verified = self.total[1].isChecked()
        for rule, (spin, check) in zip(req.credit_rules, self.rules):
            rule.min_credits = spin.value()
            rule.verified = check.isChecked()

        items = []
        t = self.liberal_table
        for r in range(t.rowCount()):
            cell = lambda c: (t.item(r, c).text().strip() if t.item(r, c) else "")
            if not cell(0):
                continue
            try:
                credits = int(cell(2))
            except ValueError:
                QMessageBox.warning(self, "입력 오류", f"'{cell(0)}'의 필요 학점은 숫자로 입력하세요.")
                return
            keywords = [k.strip() for k in cell(1).split(",") if k.strip()] or [cell(0)]
            note = t.item(r, 0).data(256) or ""
            items.append(RequiredItem(cell(0), keywords, credits, cell(3).upper() == "Y", note))
        req.required_liberal = items

        self.state.curriculum_repo.meta["verified"] = self.curriculum_check.isChecked()
        self.state.curriculum_repo.save(self.state.courses)
        self.state.save_requirements()
        QMessageBox.information(self, "저장", "졸업요건을 저장했습니다.")
