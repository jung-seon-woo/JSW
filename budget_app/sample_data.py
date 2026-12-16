"""연습용 샘플 데이터 생성기 (사회초년생 1인 가구 1년치를 가정)

직접 실행:
    python sample_data.py          기존 데이터를 지우고 새로 생성
    python sample_data.py --add    기존 데이터는 두고 추가
프로그램 안에서는 [파일] > [샘플 데이터 넣기] 메뉴를 사용하세요.

실제 가계부 데이터는 개인정보라 공개된 것이 거의 없어서,
흔한 소비 패턴(고정비, 식비 비중, 명절/휴가철 지출 등)을 흉내 낸 가짜 데이터입니다.
"""
import random
from datetime import date, timedelta

from db import EXPENSE, INCOME

# 결제수단: (이름, 초기잔액)
ACCOUNTS = [("현금", 1000000), ("체크카드", 1500000), ("신용카드", 0), ("카카오페이", 50000)]

# 지출 패턴: 카테고리 -> (메모 후보, 최소금액, 최대금액, 한 달 평균 횟수, 주 결제수단)
EXPENSE_PATTERNS = {
    "식비": (["이마트 장보기", "홈플러스 장보기", "쿠팡 식료품", "배달의민족 치킨", "배달의민족 피자",
             "요기요 중국집", "김밥천국 점심", "회사 근처 백반", "국밥", "돈까스", "편의점 도시락",
             "친구랑 저녁", "회식 2차", "마라탕", "샐러드"], 5000, 60000, 22, "체크카드"),
    "카페/간식": (["스타벅스", "이디야", "메가커피", "투썸플레이스", "빵집", "편의점 간식",
                "아이스크림", "베스킨라빈스", "디저트 카페"], 1500, 12000, 14, "체크카드"),
    "교통": (["지하철", "버스", "택시", "카카오T 택시", "KTX", "고속버스", "주유", "주차비"],
            1400, 60000, 18, "신용카드"),
    "쇼핑": (["무신사 옷", "쿠팡 생활용품", "다이소", "올리브영", "신발", "11번가", "가방",
            "전자제품 액세서리"], 3000, 150000, 4, "신용카드"),
    "문화/여가": (["CGV 영화", "메가박스 영화", "교보문고 책", "콘서트", "전시회", "볼링",
                "노래방", "PC방", "스팀 게임"], 5000, 90000, 3, "신용카드"),
    "의료": (["내과", "약국", "치과", "안과", "피부과"], 3000, 80000, 1, "체크카드"),
    "미용": (["미용실 커트", "미용실 염색", "네일", "화장품"], 10000, 90000, 1, "체크카드"),
    "교육": (["인프런 강의", "토익 응시료", "학원비", "전공 서적"], 15000, 200000, 0.5, "체크카드"),
    "경조사": (["친구 결혼식 축의금", "회사 동료 조의금", "부모님 생신 선물", "친구 생일 선물"],
             30000, 100000, 0.7, "현금"),
}
# 월별 가중치 (명절, 연말, 휴가철 등)
SEASON = {1: 1.15, 2: 1.1, 3: 0.95, 4: 0.95, 5: 1.1, 6: 0.95,
          7: 1.05, 8: 1.1, 9: 1.1, 10: 0.95, 11: 0.95, 12: 1.25}

# 고정 항목: (일, 구분, 카테고리, 금액, 결제수단, 메모)
FIXED = [
    (25, INCOME, "급여", 2850000, "체크카드", "월급"),
    (5, EXPENSE, "주거", 500000, "체크카드", "월세"),
    (10, EXPENSE, "주거", 85000, "체크카드", "관리비"),
    (15, EXPENSE, "통신", 55000, "신용카드", "휴대폰 요금"),
    (15, EXPENSE, "통신", 33000, "신용카드", "인터넷"),
    (20, EXPENSE, "구독", 13500, "신용카드", "넷플릭스"),
    (20, EXPENSE, "구독", 10900, "신용카드", "유튜브 프리미엄"),
    (27, EXPENSE, "보험", 45000, "체크카드", "실손보험"),
    (26, EXPENSE, "저축", 500000, "체크카드", "적금 이체"),
]

BUDGETS = {"식비": 450000, "카페/간식": 80000, "교통": 150000, "쇼핑": 200000,
           "문화/여가": 100000, "미용": 50000}


def generate(db, months=12, seed=None, reset=False):
    """샘플 데이터를 넣고 추가된 거래 건수를 돌려줍니다."""
    rnd = random.Random(seed)
    if reset:
        db.clear_all_data()

    # 결제수단/카테고리 준비
    existing = {a["name"] for a in db.get_accounts()}
    for name, init in ACCOUNTS:
        if name in existing:
            acc = next(a for a in db.get_accounts() if a["name"] == name)
            if reset:
                db.update_account(acc["id"], name, init)
        else:
            db.add_account(name, init)
    accs = {a["name"]: a["id"] for a in db.get_accounts()}

    cats = {(c["name"], c["type"]): c["id"] for c in db.get_categories()}

    def cat_id(name, type_):
        if (name, type_) not in cats:
            db.add_category(name, type_)
            cats.update({(c["name"], c["type"]): c["id"] for c in db.get_categories()})
        return cats[(name, type_)]

    def pick_account(main):
        # 70%는 주 결제수단, 나머지는 카드 중 하나
        return accs[main] if rnd.random() < 0.7 else accs[rnd.choice(["체크카드", "신용카드"])]

    today = date.today()
    y, m = today.year, today.month
    rows = []
    for _ in range(months):
        first = date(y, m, 1)
        last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).day
        max_day = today.day if (y, m) == (today.year, today.month) else last
        progress = max_day / last  # 이번 달은 오늘까지만

        def day_str(d):
            return first.replace(day=d).isoformat()

        # 고정 항목
        for day, type_, name, amount, acc, memo in FIXED:
            if day <= max_day:
                rows.append((day_str(day), type_, amount, cat_id(name, type_), accs[acc], memo + " [자동]"))

        # 변동 지출
        for name, (memos, lo, hi, freq, acc) in EXPENSE_PATTERNS.items():
            mean = freq * SEASON[m] * progress
            count = max(0, round(rnd.gauss(mean, max(1, mean * 0.25))))
            for _ in range(count):
                # 작은 금액이 자주 나오도록 치우친 분포
                amount = lo + (hi - lo) * rnd.random() ** 2
                amount = max(100, round(amount, -2))
                rows.append((day_str(rnd.randint(1, max_day)), EXPENSE, int(amount),
                             cat_id(name, EXPENSE), pick_account(acc), rnd.choice(memos)))

        # 계절 이벤트
        if m in (7, 8) and rnd.random() < 0.7 and max_day >= 10:
            d = rnd.randint(1, max_day)
            for memo, amt in (("여름휴가 숙소", 240000), ("여름휴가 항공권", 180000), ("여행지 식비", 95000)):
                rows.append((day_str(d), EXPENSE, amt + rnd.randint(-3, 3) * 10000,
                             cat_id("여행", EXPENSE), accs["신용카드"], memo))
        if m in (1, 2, 9) and rnd.random() < 0.8:   # 설날/추석
            d = min(rnd.randint(5, 25), max_day)
            rows.append((day_str(d), EXPENSE, 200000, cat_id("경조사", EXPENSE), accs["현금"], "명절 부모님 용돈"))
            rows.append((day_str(d), INCOME, 100000, cat_id("용돈", INCOME), accs["현금"], "명절 용돈"))
        if m == 12 and max_day >= 20:
            rows.append((day_str(min(24, max_day)), EXPENSE, 87000, cat_id("쇼핑", EXPENSE),
                         accs["신용카드"], "크리스마스 선물"))
        if m in (1, 7) and max_day >= 25:           # 상여금
            rows.append((day_str(25), INCOME, 1000000, cat_id("급여", INCOME), accs["체크카드"], "상여금"))

        # 부수입
        if rnd.random() < 0.45:
            rows.append((day_str(rnd.randint(1, max_day)), INCOME,
                         rnd.choice([15000, 30000, 50000, 80000, 120000]),
                         cat_id("부수입", INCOME), accs["카카오페이"], rnd.choice(["당근마켓 중고거래", "번개장터 판매", "설문조사 리워드"])))
        if max_day >= 21:
            rows.append((day_str(21), INCOME, rnd.randint(800, 2500), cat_id("기타수입", INCOME),
                         accs["체크카드"], "예금 이자"))

        m -= 1
        if m == 0:
            y, m = y - 1, 12

    rows.sort()
    with db.conn:   # 한 번에 저장 (빠름)
        db.conn.executemany(
            "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
            " VALUES (?, ?, ?, ?, ?, ?)", rows)

    # 예산 (최근 3개월)
    month = today.strftime("%Y-%m")
    for k in range(3):
        mon = f"{(today.year * 12 + today.month - 1 - k) // 12:04d}-{(today.month - 1 - k) % 12 + 1:02d}"
        for name, limit in BUDGETS.items():
            db.set_budget(cat_id(name, EXPENSE), mon, limit)

    # 고정 항목 등록 (이미 넣은 달은 다시 넣지 않도록 last_applied_month 설정)
    if reset or not db.get_recurring():
        prev_month = f"{(today.year * 12 + today.month - 2) // 12:04d}-{(today.month - 2) % 12 + 1:02d}"
        for day, type_, name, amount, acc, memo in FIXED:
            db.add_recurring(day, type_, amount, cat_id(name, type_), accs[acc], memo)
            applied = month if day <= today.day else prev_month
            db.conn.execute("UPDATE recurring SET last_applied_month=? WHERE id=(SELECT MAX(id) FROM recurring)",
                            (applied,))
        db.conn.commit()
    return len(rows)


if __name__ == "__main__":
    import os
    import sys
    from db import BudgetDB
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "budget.db")
    db = BudgetDB(path)
    n = generate(db, reset="--add" not in sys.argv)
    print(f"샘플 {n}건 생성 완료 → {path}")
    db.close()
