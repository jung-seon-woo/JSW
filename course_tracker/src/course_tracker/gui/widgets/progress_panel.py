"""졸업요건 탭: 학점 진행률, 필수 교양 체크, 미이수 전공필수, 졸업인증."""

from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from course_tracker.gui.state import AppState
from course_tracker.services.graduation import Progress

UNVERIFIED = ' <span style="color:#d35400">[임시값·확인 필요]</span>'


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear(item.layout())


class GraduationTab(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state

        self.headline = QLabel()
        self.headline.setObjectName("headline")

        self.credit_box = QGroupBox("학점 요건")
        self.credit_grid = QGridLayout(self.credit_box)
        self.liberal_box = QGroupBox("필수 교양")
        self.liberal_layout = QVBoxLayout(self.liberal_box)
        self.major_box = QGroupBox("미이수 전공필수")
        self.major_layout = QVBoxLayout(self.major_box)
        self.cert_box = QGroupBox("학점 외 요건 (직접 체크)")
        self.cert_layout = QVBoxLayout(self.cert_box)

        side = QHBoxLayout()
        side.addWidget(self.liberal_box, 1)
        right = QVBoxLayout()
        right.addWidget(self.major_box)
        right.addWidget(self.cert_box)
        side.addLayout(right, 1)

        content = QWidget()
        inner = QVBoxLayout(content)
        inner.addWidget(self.headline)
        inner.addWidget(self.credit_box)
        inner.addLayout(side)
        inner.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)

        state.changed.connect(self.refresh)
        self.refresh()

    def _add_progress_row(self, row: int, p: Progress):
        label = QLabel(p.label + ("" if p.verified else UNVERIFIED))
        if p.note:
            label.setToolTip(p.note)
        bar = QProgressBar(maximum=max(p.required, 1), value=min(p.earned, p.required))
        bar.setFormat(f"{p.earned} / {p.required} 학점")
        bar.setProperty("done", p.done)
        bar.style().unpolish(bar)
        bar.style().polish(bar)
        extra = "✅ 충족" if p.done else f"{p.remaining}학점 남음"
        if p.in_progress:
            extra += f"  (수강중 {p.in_progress})"
        self.credit_grid.addWidget(label, row, 0)
        self.credit_grid.addWidget(bar, row, 1)
        self.credit_grid.addWidget(QLabel(extra), row, 2)

    def refresh(self):
        rep = self.state.report()

        if rep.graduable:
            self.headline.setText(f"🎓 졸업요건을 모두 충족했습니다!  (누적 평점 {rep.gpa:.2f})")
        else:
            self.headline.setText(
                f"졸업까지 <b>{rep.total.remaining}학점</b> 남음"
                f"&nbsp;&nbsp;·&nbsp;&nbsp;누적 평점 <b>{rep.gpa:.2f}</b> / 4.5"
            )

        # 학점 요건
        _clear(self.credit_grid)
        self.credit_grid.setColumnStretch(1, 1)
        self._add_progress_row(0, rep.total)
        for i, p in enumerate(rep.rules, start=1):
            self._add_progress_row(i, p)

        # 필수 교양
        _clear(self.liberal_layout)
        for ip in rep.liberal_items:
            mark = "✅" if ip.done else "○"
            text = f"{mark} {ip.item.label}  ({ip.earned}/{ip.item.min_credits}학점)"
            if not ip.item.verified:
                text += UNVERIFIED
            if ip.matched:
                text += f'<br><span style="color:#666">&nbsp;&nbsp;&nbsp;&nbsp;인정: {", ".join(ip.matched)}</span>'
            lbl = QLabel(text)
            if ip.item.note:
                lbl.setToolTip(ip.item.note)
            self.liberal_layout.addWidget(lbl)
        self.liberal_layout.addStretch()

        # 전공필수
        _clear(self.major_layout)
        has_required = any(c.category == "전공필수" for c in self.state.courses)
        if not has_required:
            msg = QLabel("교육과정에 '전공필수'로 지정된 과목이 없습니다.\n[교육과정] 탭에서 과목을 더블클릭해 이수구분을 지정하세요.")
            msg.setObjectName("hint")
            msg.setWordWrap(True)
            self.major_layout.addWidget(msg)
        elif not rep.missing_major_required:
            self.major_layout.addWidget(QLabel("✅ 전공필수를 모두 이수했습니다."))
        else:
            for c in rep.missing_major_required:
                when = f"{c.year}-{c.semester}" if c.year else "-"
                self.major_layout.addWidget(QLabel(f"○ {c.name} ({c.credits}학점, 권장 {when})"))

        # 졸업인증 등
        _clear(self.cert_layout)
        for cert in self.state.requirements.certifications:
            cb = QCheckBox(cert.label + ("" if cert.verified else "  [확인 필요]"))
            cb.setChecked(rep.certifications_done.get(cert.key, False))
            cb.toggled.connect(lambda checked, k=cert.key: self.state.set_cert(k, checked))
            self.cert_layout.addWidget(cb)
