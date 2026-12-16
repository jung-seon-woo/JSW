"""프로그램 시작점:  uv run course-tracker"""

import sys

from PySide6.QtWidgets import QApplication

from course_tracker.config import CURRICULUM_FILE, REQUIREMENTS_FILE, USER_DB_FILE
from course_tracker.gui.main_window import MainWindow
from course_tracker.gui.state import AppState
from course_tracker.services.repository import (
    CurriculumRepository,
    RecordRepository,
    RequirementsRepository,
)


def main() -> None:
    app = QApplication(sys.argv)
    state = AppState(
        CurriculumRepository(CURRICULUM_FILE),
        RequirementsRepository(REQUIREMENTS_FILE),
        RecordRepository(USER_DB_FILE),
    )
    window = MainWindow(state)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
