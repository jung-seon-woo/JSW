"""가계부 데이터베이스 처리 모듈 (SQLite)

금액은 원 단위 정수(int)로 저장합니다.
날짜는 'YYYY-MM-DD', 월은 'YYYY-MM' 문자열로 다룹니다.
"""
import csv
import shutil
import sqlite3
from datetime import date, datetime

INCOME = "수입"
EXPENSE = "지출"

DEFAULT_CATEGORIES = [
    ("급여", INCOME), ("용돈", INCOME), ("부수입", INCOME), ("기타수입", INCOME),
    ("식비", EXPENSE), ("카페/간식", EXPENSE), ("교통", EXPENSE), ("주거", EXPENSE),
    ("통신", EXPENSE), ("쇼핑", EXPENSE), ("문화/여가", EXPENSE), ("의료", EXPENSE),
    ("교육", EXPENSE), ("구독", EXPENSE), ("기타지출", EXPENSE),
]
DEFAULT_ACCOUNTS = [("현금", 0), ("체크카드", 0), ("신용카드", 0)]


def validate_date(text):
    """'YYYY-MM-DD' 형식인지 확인하고 그대로 돌려줍니다. 틀리면 ValueError."""
    datetime.strptime(text, "%Y-%m-%d")
    return text


def validate_month(text):
    datetime.strptime(text, "%Y-%m")
    return text


def parse_amount(text):
    """'12,000' 같은 입력을 양의 정수로 바꿉니다."""
    value = int(str(text).replace(",", "").replace("원", "").strip())
    if value <= 0:
        raise ValueError("금액은 0보다 커야 합니다.")
    return value


class BudgetDB:
    def __init__(self, path):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._create_tables()

    # ------------------------------------------------------------ 초기화
    def _create_tables(self):
        c = self.conn
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS categories (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT NOT NULL CHECK (type IN ('수입', '지출')),
                UNIQUE (name, type)
            );
            CREATE TABLE IF NOT EXISTS accounts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                name            TEXT NOT NULL UNIQUE,
                initial_balance INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT NOT NULL,
                type        TEXT NOT NULL CHECK (type IN ('수입', '지출')),
                amount      INTEGER NOT NULL CHECK (amount > 0),
                category_id INTEGER NOT NULL REFERENCES categories(id),
                account_id  INTEGER NOT NULL REFERENCES accounts(id),
                memo        TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
            CREATE TABLE IF NOT EXISTS budgets (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id  INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                month        TEXT NOT NULL,
                limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
                UNIQUE (category_id, month)
            );
            CREATE TABLE IF NOT EXISTS recurring (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                day                INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
                type               TEXT NOT NULL CHECK (type IN ('수입', '지출')),
                amount             INTEGER NOT NULL CHECK (amount > 0),
                category_id        INTEGER NOT NULL REFERENCES categories(id),
                account_id         INTEGER NOT NULL REFERENCES accounts(id),
                memo               TEXT DEFAULT '',
                last_applied_month TEXT DEFAULT ''
            );
            """
        )
        if c.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            c.executemany("INSERT INTO categories(name, type) VALUES (?, ?)", DEFAULT_CATEGORIES)
        if c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
            c.executemany("INSERT INTO accounts(name, initial_balance) VALUES (?, ?)", DEFAULT_ACCOUNTS)
        c.commit()

    def close(self):
        self.conn.close()

    # ------------------------------------------------------------ 카테고리
    def get_categories(self, type_=None):
        if type_:
            return self.conn.execute(
                "SELECT * FROM categories WHERE type=? ORDER BY id", (type_,)).fetchall()
        return self.conn.execute("SELECT * FROM categories ORDER BY type DESC, id").fetchall()

    def add_category(self, name, type_):
        self.conn.execute("INSERT INTO categories(name, type) VALUES (?, ?)", (name.strip(), type_))
        self.conn.commit()

    def rename_category(self, cat_id, name):
        self.conn.execute("UPDATE categories SET name=? WHERE id=?", (name.strip(), cat_id))
        self.conn.commit()

    def delete_category(self, cat_id):
        """사용 중인 카테고리는 삭제하지 않습니다."""
        used = self.conn.execute(
            "SELECT (SELECT COUNT(*) FROM transactions WHERE category_id=?)"
            " + (SELECT COUNT(*) FROM recurring WHERE category_id=?)",
            (cat_id, cat_id)).fetchone()[0]
        if used:
            raise ValueError(f"이 카테고리를 쓰는 내역이 {used}건 있어서 삭제할 수 없습니다.")
        self.conn.execute("DELETE FROM categories WHERE id=?", (cat_id,))
        self.conn.commit()

    # ------------------------------------------------------------ 계좌(결제수단)
    def get_accounts(self):
        return self.conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()

    def add_account(self, name, initial_balance=0):
        self.conn.execute("INSERT INTO accounts(name, initial_balance) VALUES (?, ?)",
                          (name.strip(), int(initial_balance)))
        self.conn.commit()

    def update_account(self, acc_id, name, initial_balance):
        self.conn.execute("UPDATE accounts SET name=?, initial_balance=? WHERE id=?",
                          (name.strip(), int(initial_balance), acc_id))
        self.conn.commit()

    def delete_account(self, acc_id):
        used = self.conn.execute(
            "SELECT (SELECT COUNT(*) FROM transactions WHERE account_id=?)"
            " + (SELECT COUNT(*) FROM recurring WHERE account_id=?)",
            (acc_id, acc_id)).fetchone()[0]
        if used:
            raise ValueError(f"이 결제수단을 쓰는 내역이 {used}건 있어서 삭제할 수 없습니다.")
        self.conn.execute("DELETE FROM accounts WHERE id=?", (acc_id,))
        self.conn.commit()

    def account_balances(self):
        """결제수단별 현재 잔액 = 초기잔액 + 수입 - 지출"""
        return self.conn.execute(
            """
            SELECT a.id, a.name, a.initial_balance,
                   a.initial_balance
                   + COALESCE(SUM(CASE WHEN t.type='수입' THEN t.amount END), 0)
                   - COALESCE(SUM(CASE WHEN t.type='지출' THEN t.amount END), 0) AS balance
            FROM accounts a LEFT JOIN transactions t ON t.account_id = a.id
            GROUP BY a.id ORDER BY a.id
            """).fetchall()

    # ------------------------------------------------------------ 거래 내역
    def add_transaction(self, date_, type_, amount, category_id, account_id, memo=""):
        cur = self.conn.execute(
            "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (validate_date(date_), type_, int(amount), category_id, account_id, memo.strip()))
        self.conn.commit()
        return cur.lastrowid

    def update_transaction(self, tx_id, date_, type_, amount, category_id, account_id, memo=""):
        self.conn.execute(
            "UPDATE transactions SET date=?, type=?, amount=?, category_id=?, account_id=?, memo=?"
            " WHERE id=?",
            (validate_date(date_), type_, int(amount), category_id, account_id, memo.strip(), tx_id))
        self.conn.commit()

    def delete_transaction(self, tx_id):
        self.conn.execute("DELETE FROM transactions WHERE id=?", (tx_id,))
        self.conn.commit()

    def clear_all_data(self):
        """거래, 예산, 고정 항목을 모두 지웁니다. (카테고리/결제수단은 유지)"""
        self.conn.executescript(
            "DELETE FROM transactions; DELETE FROM budgets; DELETE FROM recurring;")
        self.conn.commit()

    def get_transaction(self, tx_id):
        return self.conn.execute("SELECT * FROM transactions WHERE id=?", (tx_id,)).fetchone()

    def search_transactions(self, start=None, end=None, type_=None, category_id=None,
                            account_id=None, keyword=None, min_amount=None, max_amount=None,
                            query=None):
        """조건에 맞는 거래 목록 (최신순). 모든 조건은 선택 사항입니다.

        query: 통합 검색어. 띄어쓰기로 여러 단어를 넣으면 모두 포함된 내역만 찾습니다.
               각 단어는 메모, 카테고리, 결제수단, 금액, 날짜 중 하나에 들어 있으면 일치합니다.
               예) "커피 카드"  "12,000"  "12-25"
        """
        sql = """
            SELECT t.*, c.name AS category, a.name AS account
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            JOIN accounts a ON a.id = t.account_id
            WHERE 1=1
        """
        params = []
        if start:
            sql += " AND t.date >= ?"; params.append(start)
        if end:
            sql += " AND t.date <= ?"; params.append(end)
        if type_:
            sql += " AND t.type = ?"; params.append(type_)
        if category_id:
            sql += " AND t.category_id = ?"; params.append(category_id)
        if account_id:
            sql += " AND t.account_id = ?"; params.append(account_id)
        if keyword:
            sql += " AND t.memo LIKE ?"; params.append(f"%{keyword}%")
        if min_amount is not None:
            sql += " AND t.amount >= ?"; params.append(min_amount)
        if max_amount is not None:
            sql += " AND t.amount <= ?"; params.append(max_amount)
        for word in (query or "").split():
            like = f"%{word}%"
            amount_like = f"%{word.replace(',', '').replace('원', '')}%"
            sql += (" AND (t.memo LIKE ? OR c.name LIKE ? OR a.name LIKE ?"
                    " OR CAST(t.amount AS TEXT) LIKE ? OR t.date LIKE ? OR t.type = ?)")
            params += [like, like, like, amount_like, like, word]
        sql += " ORDER BY t.date DESC, t.id DESC"
        return self.conn.execute(sql, params).fetchall()

    # ------------------------------------------------------------ 통계
    def month_summary(self, month):
        row = self.conn.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN type='수입' THEN amount END), 0) AS income,
                   COALESCE(SUM(CASE WHEN type='지출' THEN amount END), 0) AS expense
            FROM transactions WHERE substr(date, 1, 7) = ?
            """, (month,)).fetchone()
        return {"income": row["income"], "expense": row["expense"],
                "net": row["income"] - row["expense"]}

    def category_totals(self, month, type_=EXPENSE):
        return self.conn.execute(
            """
            SELECT c.id, c.name, SUM(t.amount) AS total
            FROM transactions t JOIN categories c ON c.id = t.category_id
            WHERE substr(t.date, 1, 7) = ? AND t.type = ?
            GROUP BY c.id ORDER BY total DESC
            """, (month, type_)).fetchall()

    def monthly_trend(self, end_month, count=6):
        """end_month를 포함한 최근 count개월의 (월, 수입, 지출) 목록"""
        y, m = map(int, end_month.split("-"))
        months = []
        for _ in range(count):
            months.append(f"{y:04d}-{m:02d}")
            m -= 1
            if m == 0:
                y, m = y - 1, 12
        months.reverse()
        result = []
        for mon in months:
            s = self.month_summary(mon)
            result.append((mon, s["income"], s["expense"]))
        return result

    # ------------------------------------------------------------ 예산
    def set_budget(self, category_id, month, limit_amount):
        self.conn.execute(
            "INSERT INTO budgets(category_id, month, limit_amount) VALUES (?, ?, ?)"
            " ON CONFLICT(category_id, month) DO UPDATE SET limit_amount=excluded.limit_amount",
            (category_id, validate_month(month), int(limit_amount)))
        self.conn.commit()

    def delete_budget(self, budget_id):
        self.conn.execute("DELETE FROM budgets WHERE id=?", (budget_id,))
        self.conn.commit()

    def copy_budgets(self, from_month, to_month):
        """지난달 예산을 이번 달로 복사 (이미 있는 카테고리는 건너뜀)"""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO budgets(category_id, month, limit_amount)"
            " SELECT category_id, ?, limit_amount FROM budgets WHERE month=?",
            (to_month, from_month))
        self.conn.commit()
        return cur.rowcount

    def budget_status(self, month):
        """예산 대비 실제 지출"""
        return self.conn.execute(
            """
            SELECT b.id, b.category_id, c.name, b.limit_amount,
                   COALESCE((SELECT SUM(amount) FROM transactions t
                             WHERE t.category_id = b.category_id AND t.type='지출'
                               AND substr(t.date, 1, 7) = b.month), 0) AS spent
            FROM budgets b JOIN categories c ON c.id = b.category_id
            WHERE b.month = ? ORDER BY c.id
            """, (month,)).fetchall()

    # ------------------------------------------------------------ 고정 지출/수입
    def get_recurring(self):
        return self.conn.execute(
            """
            SELECT r.*, c.name AS category, a.name AS account
            FROM recurring r
            JOIN categories c ON c.id = r.category_id
            JOIN accounts a ON a.id = r.account_id
            ORDER BY r.day
            """).fetchall()

    def add_recurring(self, day, type_, amount, category_id, account_id, memo=""):
        self.conn.execute(
            "INSERT INTO recurring(day, type, amount, category_id, account_id, memo)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (int(day), type_, int(amount), category_id, account_id, memo.strip()))
        self.conn.commit()

    def delete_recurring(self, rec_id):
        self.conn.execute("DELETE FROM recurring WHERE id=?", (rec_id,))
        self.conn.commit()

    def apply_recurring(self, today=None):
        """오늘까지 도래한 고정 항목을 이번 달 내역으로 자동 등록합니다.
        한 달에 한 번만 등록되도록 last_applied_month로 기록합니다."""
        today = today or date.today()
        month = today.strftime("%Y-%m")
        added = 0
        for r in self.conn.execute("SELECT * FROM recurring").fetchall():
            if r["last_applied_month"] >= month:
                continue
            # 31일 설정인데 이번 달이 30일까지면 말일로 처리
            last_day = _last_day_of_month(today.year, today.month)
            day = min(r["day"], last_day)
            if today.day < day:
                continue
            self.conn.execute(
                "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (f"{month}-{day:02d}", r["type"], r["amount"], r["category_id"],
                 r["account_id"], (r["memo"] or "") + " [자동]"))
            self.conn.execute("UPDATE recurring SET last_applied_month=? WHERE id=?",
                              (month, r["id"]))
            added += 1
        self.conn.commit()
        return added

    # ------------------------------------------------------------ 내보내기/가져오기/백업
    CSV_HEADER = ["날짜", "구분", "금액", "카테고리", "결제수단", "메모"]

    def export_csv(self, path, rows=None):
        rows = rows if rows is not None else self.search_transactions()
        # utf-8-sig: 엑셀에서 한글이 깨지지 않도록 BOM 포함
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(self.CSV_HEADER)
            for r in rows:
                w.writerow([r["date"], r["type"], r["amount"], r["category"],
                            r["account"], r["memo"]])
        return len(rows)

    def import_csv(self, path):
        """export_csv와 같은 형식의 CSV를 읽어옵니다.
        없는 카테고리/결제수단은 새로 만듭니다. (성공 건수, 실패 줄 목록) 반환"""
        ok, errors = 0, []
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for line_no, row in enumerate(reader, start=2):
                try:
                    type_ = row["구분"].strip()
                    if type_ not in (INCOME, EXPENSE):
                        raise ValueError("구분은 수입/지출이어야 합니다")
                    cat_id = self._get_or_create_category(row["카테고리"], type_)
                    acc_id = self._get_or_create_account(row["결제수단"])
                    self.conn.execute(
                        "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
                        " VALUES (?, ?, ?, ?, ?, ?)",
                        (validate_date(row["날짜"].strip()), type_, parse_amount(row["금액"]),
                         cat_id, acc_id, (row.get("메모") or "").strip()))
                    ok += 1
                except (KeyError, ValueError, sqlite3.Error) as e:
                    errors.append(f"{line_no}번째 줄: {e}")
        self.conn.commit()
        return ok, errors

    def _get_or_create_category(self, name, type_):
        name = name.strip()
        row = self.conn.execute("SELECT id FROM categories WHERE name=? AND type=?",
                                (name, type_)).fetchone()
        if row:
            return row["id"]
        return self.conn.execute("INSERT INTO categories(name, type) VALUES (?, ?)",
                                 (name, type_)).lastrowid

    def _get_or_create_account(self, name):
        name = name.strip()
        row = self.conn.execute("SELECT id FROM accounts WHERE name=?", (name,)).fetchone()
        if row:
            return row["id"]
        return self.conn.execute("INSERT INTO accounts(name) VALUES (?)", (name,)).lastrowid

    def backup(self, dest_path):
        self.conn.commit()
        dest = sqlite3.connect(dest_path)
        with dest:
            self.conn.backup(dest)
        dest.close()

    def restore(self, src_path):
        """백업 파일로 현재 DB를 덮어씁니다."""
        # 올바른 가계부 파일인지 먼저 확인
        test = sqlite3.connect(src_path)
        try:
            test.execute("SELECT COUNT(*) FROM transactions").fetchone()
        finally:
            test.close()
        self.conn.close()
        shutil.copyfile(src_path, self.path)
        self.__init__(self.path)


def _last_day_of_month(year, month):
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - date(year, month, 1)).days
