from PySide6.QtWidgets import QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from course_tracker.config import APP_TITLE
from course_tracker.gui.state import AppState
from course_tracker.gui.widgets.course_table import CurriculumTab
from course_tracker.gui.widgets.progress_panel import GraduationTab
from course_tracker.gui.widgets.requirements_editor import RequirementsEditor
from course_tracker.gui.widgets.semester_view import RecordsTab

STYLE = """
QWidget { font-family: "Malgun Gothic"; font-size: 10pt; }
QPushButton { padding: 6px 14px; }
QPushButton#primary { background: #1565c0; color: white; border: none; border-radius: 4px; }
QPushButton#primary:hover { background: #0d47a1; }
QLabel#banner { background: #fff3e0; color: #e65100; padding: 8px; border: 1px solid #ffcc80; border-radius: 4px; }
QLabel#headline { font-size: 15pt; padding: 8px 0; }
QLabel#stats { font-size: 11pt; padding: 6px 0; }
QLabel#hint { color: #777; }
QGroupBox { font-weight: bold; margin-top: 10px; }
QGroupBox QLabel, QGroupBox QCheckBox { font-weight: normal; }
QProgressBar { height: 22px; text-align: center; border: 1px solid #bbb; border-radius: 4px; }
QProgressBar::chunk { background: #42a5f5; border-radius: 3px; }
QProgressBar[done="true"]::chunk { background: #66bb6a; }
"""


class MainWindow(QMainWindow):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.setWindowTitle(APP_TITLE)
        self.resize(1100, 720)
        self.setStyleSheet(STYLE)

        self.banner = QLabel()
        self.banner.setObjectName("banner")
        self.banner.setWordWrap(True)

        self.tabs = QTabWidget()
        self.tabs.addTab(GraduationTab(state), "🎓 졸업요건")
        self.tabs.addTab(RecordsTab(state), "📝 내 수강과목")
        self.tabs.addTab(CurriculumTab(state), "📚 교육과정")
        self.tabs.addTab(RequirementsEditor(state), "⚙ 졸업요건 설정")

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(self.banner)
        layout.addWidget(self.tabs)
        self.setCentralWidget(central)

        state.changed.connect(self.update_banner)
        self.update_banner()

    def update_banner(self):
        unverified = not self.state.requirements.all_verified or not self.state.curriculum_repo.meta.get("verified", False)
        self.banner.setVisible(unverified)
        self.banner.setText(
            "⚠ 일부 졸업요건·교육과정 데이터는 학교 홈페이지 공개 자료를 바탕으로 한 <b>임시값</b>입니다. "
            "학생지원통합시스템의 '졸업요건확인' 또는 학과 사무실(053-850-2880)에서 확인한 뒤 "
            "[졸업요건 설정]·[교육과정] 탭에서 고쳐 주세요."
        )
