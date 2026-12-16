# 수강과목 관리 프로그램

대구가톨릭대학교 AI빅데이터공학과 2020학번 기준으로 만든 수강과목·졸업요건 관리 프로그램입니다. (Python + PySide6 + uv)

## 실행

```bash
uv sync               # 처음 한 번
uv run course-tracker # 프로그램 실행
uv run pytest         # 테스트
```

## 화면 구성

| 탭 | 기능 |
|---|---|
| 🎓 졸업요건 | 총·전공·교양 학점 진행률, 필수 교양 이수 여부, 미이수 전공필수, 봉사 등 학점 외 요건 체크 |
| 📝 내 수강과목 | 학기별 이수과목, 학기 평점과 누적 평점 (4.5 만점), 재수강 자동 처리 |
| 📚 교육과정 | 학과 과목 표 (검색, 학년·이수구분 필터, 이수 상태 색 표시) → **선택 후 '내 수강과목에 추가'** |
| ⚙ 졸업요건 설정 | 졸업학점, 필수 교양 등 요건 값 수정 |

## ⚠ 처음 쓰기 전에: 데이터 확인

학교 홈페이지 공개 자료로 만든 **임시값**이 들어 있습니다. 학생지원통합시스템의 **졸업요건확인** 메뉴나 학과 사무실(053-850-2880)에서 확인한 뒤 고쳐 주세요.

| 항목 | 현재 값 | 상태 |
|---|---|---|
| 성적 체계 (A+ 4.5, P/F 평점 제외, 재수강 최고 A) | 적용됨 | ✅ 학교 학사안내로 확인 |
| AI활용창의적문제해결 (19~24학번 필수) | 2학점 | ✅ 확인 |
| 과목명·권장 학년/학기 32과목 | 학과 홈페이지 기준 | ⚠ 현행 교육과정이라 2020학번과 다를 수 있음. 8과목은 홈페이지에 이름이 없어 빠짐 |
| 과목 학점 / 이수구분 / 과목코드 | 3학점 / 전공선택 / AIB… | ⚠ 임시값. **전공필수 과목 지정 필요** |
| 총 졸업학점 | 130 | ⚠ 임시값 |
| 전공 최소학점 | 60 | ⚠ 2026학번 기준 문구 |
| 교양 최소학점 | 30 | ⚠ 임시값 |
| 참삶의길Ⅰ·Ⅱ, 인성캠프, 외국어 4학점, 대가진로길라잡이 | | ⚠ 2026학번 기준 목록을 참고함 |
| 사회봉사 32시간 | | ⚠ 원문 미확인 |

- **교육과정**: [교육과정] 탭에서 과목을 더블클릭해 고칩니다. 데이터는 `data/curriculum/aibigdata_2020.json`에 저장됩니다.
- **졸업요건**: [졸업요건 설정] 탭에서 고칩니다. 데이터는 `data/requirements/graduation_2020.json`에 저장됩니다.
- 모두 확인한 뒤 '확인됨'에 체크하면 상단 경고가 사라집니다.

## 폴더 구조

```
course_tracker/
├─ data/
│  ├─ curriculum/aibigdata_2020.json     교육과정
│  ├─ requirements/graduation_2020.json  졸업요건
│  └─ user/my_courses.db                 내 수강기록 (SQLite, 개인정보)
├─ src/course_tracker/
│  ├─ main.py          시작점
│  ├─ config.py        경로, 이수구분, 성적표
│  ├─ models/          Course, Record, Requirements (dataclass)
│  ├─ services/        repository(저장), gpa(평점), graduation(졸업판정): GUI와 분리
│  └─ gui/             main_window, state, widgets/, dialogs/
└─ tests/              평점·졸업판정 테스트
```

## 참고 자료

- 학과 소개·교육과정: https://academics.cu.ac.kr/home/about/software/bigdata/
- 학사안내 (졸업요건): https://www.cu.ac.kr/life/academic/affairs
- 수업 및 성적: https://www.cu.ac.kr/life/academic/lesson
