"""경로와 상수 설정."""

from pathlib import Path

# 프로젝트 루트 (src/course_tracker/config.py 기준 두 단계 위)
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"

CURRICULUM_FILE = DATA_DIR / "curriculum" / "aibigdata_2020.json"
REQUIREMENTS_FILE = DATA_DIR / "requirements" / "graduation_2020.json"
USER_DB_FILE = DATA_DIR / "user" / "my_courses.db"

APP_TITLE = "수강과목 관리 - 대구가톨릭대 AI빅데이터공학과 (2020학번)"

# 이수구분
CATEGORIES = ["전공필수", "전공선택", "교양필수", "교양선택", "일반선택"]
MAJOR_CATEGORIES = ("전공필수", "전공선택")

# 학기 (정렬 순서대로)
TERMS = ["1학기", "여름학기", "2학기", "겨울학기"]

# 성적 → 평점 (4.5 만점). P/NP 는 평점 계산에서 제외. "" = 수강중(성적 미입력)
GRADE_POINTS = {
    "A+": 4.5, "A": 4.0, "B+": 3.5, "B": 3.0, "C+": 2.5,
    "C": 2.0, "D+": 1.5, "D": 1.0, "F": 0.0,
}
GRADES = list(GRADE_POINTS) + ["P", "NP", ""]
FAIL_GRADES = ("F", "NP")
IN_PROGRESS = ""
