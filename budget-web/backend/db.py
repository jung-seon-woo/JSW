"""가계부 데이터베이스 처리 (Supabase Postgres)

데스크톱 버전 budget_app/db.py 의 SQLite 코드를 Postgres 용으로 옮긴 것입니다.
금액은 원 단위 정수, 날짜는 'YYYY-MM-DD', 월은 'YYYY-MM' 문자열로 주고받습니다.
"""
import csv
import io
import os
from contextlib import contextmanager
from datetime import date, datetime

import psycopg
from psycopg.rows import dict_row

INCOME = "수입"
EXPENSE = "지출"
TYPES = (INCOME, EXPENSE)

DEFAULT_CATEGORIES = [
    ("급여", INCOME), ("용돈", INCOME), ("부수입", INCOME), ("기타수입", INCOME),
    ("식비", EXPENSE), ("카페/간식", EXPENSE), ("교통", EXPENSE), ("주거", EXPENSE),
    ("통신", EXPENSE), ("쇼핑", EXPENSE), ("문화/여가", EXPENSE), ("의료", EXPENSE),
    ("교육", EXPENSE), ("구독", EXPENSE), ("기타지출", EXPENSE),
]
DEFAULT_ACCOUNTS = [("현금", 0), ("체크카드", 0), ("신용카드", 0)]


def validate_date(text):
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


def shift_month(month, delta):
    y, m = map(int, month.split("-"))
    k = y * 12 + (m - 1) + delta
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def last_day_of_month(year, month):
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - date(year, month, 1)).days


def month_range_end(month):
    """'2026-02' -> '2026-02-28' (그 달의 마지막 날)"""
    y, m = map(int, month.split("-"))
    return f"{month}-{last_day_of_month(y, m):02d}"


@contextmanager
def connect():
    """요청마다 연결을 열고 닫습니다. (Vercel 서버리스 + Supabase 트랜잭션 풀러)"""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL 환경변수가 없습니다. .env.example 을 참고하세요.")
    # 트랜잭션 풀러는 prepared statement 를 지원하지 않으므로 prepare_threshold=None
    # 요청 하나 = 트랜잭션 하나. 블록이 정상 종료되면 커밋, 예외가 나면 롤백됩니다.
    with psycopg.connect(url, row_factory=dict_row, prepare_threshold=None) as conn:
        conn.execute("SET LOCAL search_path TO budget")
        yield BudgetDB(conn)


def _row(r):
    """date 객체를 'YYYY-MM-DD' 문자열로 바꿔 JSON 으로 보내기 쉽게 합니다."""
    if r is None:
        return None
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in r.items()}


class BudgetDB:
    def __init__(self, conn):
        self.conn = conn

    def q(self, sql, params=()):
        return [_row(r) for r in self.conn.execute(sql, params).fetchall()]

    def one(self, sql, params=()):
        return _row(self.conn.execute(sql, params).fetchone())

    def ensure_defaults(self):
        if self.one("SELECT COUNT(*) AS n FROM categories")["n"] == 0:
            with self.conn.cursor() as cur:
                cur.executemany("INSERT INTO categories(name, type) VALUES (%s, %s)", DEFAULT_CATEGORIES)
        if self.one("SELECT COUNT(*) AS n FROM accounts")["n"] == 0:
            with self.conn.cursor() as cur:
                cur.executemany("INSERT INTO accounts(name, initial_balance) VALUES (%s, %s)",
                                DEFAULT_ACCOUNTS)

    # ------------------------------------------------------------ 카테고리
    def get_categories(self, type_=None):
        if type_:
            return self.q("SELECT * FROM categories WHERE type=%s ORDER BY id", (type_,))
        return self.q("SELECT * FROM categories ORDER BY type DESC, id")

    def add_category(self, name, type_):
        return self.one("INSERT INTO categories(name, type) VALUES (%s, %s) RETURNING *",
                        (name.strip(), type_))

    def rename_category(self, cat_id, name):
        self.conn.execute("UPDATE categories SET name=%s WHERE id=%s", (name.strip(), cat_id))

    def delete_category(self, cat_id):
        used = self.one(
            "SELECT (SELECT COUNT(*) FROM transactions WHERE category_id=%s)"
            " + (SELECT COUNT(*) FROM recurring WHERE category_id=%s) AS n",
            (cat_id, cat_id))["n"]
        if used:
            raise ValueError(f"이 카테고리를 쓰는 내역이 {used}건 있어서 삭제할 수 없습니다.")
        self.conn.execute("DELETE FROM categories WHERE id=%s", (cat_id,))

    # ------------------------------------------------------------ 결제수단
    def account_balances(self):
        """결제수단별 현재 잔액 = 초기잔액 + 수입 - 지출"""
        return self.q(
            """
            SELECT a.id, a.name, a.initial_balance,
                   a.initial_balance
                   + COALESCE(SUM(CASE WHEN t.type='수입' THEN t.amount END), 0)
                   - COALESCE(SUM(CASE WHEN t.type='지출' THEN t.amount END), 0) AS balance
            FROM accounts a LEFT JOIN transactions t ON t.account_id = a.id
            GROUP BY a.id ORDER BY a.id
            """)

    def add_account(self, name, initial_balance=0):
        return self.one("INSERT INTO accounts(name, initial_balance) VALUES (%s, %s) RETURNING *",
                        (name.strip(), int(initial_balance)))

    def update_account(self, acc_id, name, initial_balance):
        self.conn.execute("UPDATE accounts SET name=%s, initial_balance=%s WHERE id=%s",
                          (name.strip(), int(initial_balance), acc_id))

    def delete_account(self, acc_id):
        used = self.one(
            "SELECT (SELECT COUNT(*) FROM transactions WHERE account_id=%s)"
            " + (SELECT COUNT(*) FROM recurring WHERE account_id=%s) AS n",
            (acc_id, acc_id))["n"]
        if used:
            raise ValueError(f"이 결제수단을 쓰는 내역이 {used}건 있어서 삭제할 수 없습니다.")
        self.conn.execute("DELETE FROM accounts WHERE id=%s", (acc_id,))

    # ------------------------------------------------------------ 거래 내역
    def add_transaction(self, date_, type_, amount, category_id, account_id, memo=""):
        return self.one(
            "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (validate_date(date_), type_, int(amount), category_id, account_id, memo.strip()))["id"]

    def update_transaction(self, tx_id, date_, type_, amount, category_id, account_id, memo=""):
        self.conn.execute(
            "UPDATE transactions SET date=%s, type=%s, amount=%s, category_id=%s, account_id=%s,"
            " memo=%s WHERE id=%s",
            (validate_date(date_), type_, int(amount), category_id, account_id, memo.strip(), tx_id))

    def delete_transaction(self, tx_id):
        self.conn.execute("DELETE FROM transactions WHERE id=%s", (tx_id,))

    def search_transactions(self, start=None, end=None, type_=None, category_ids=None,
                            account_id=None, min_amount=None, max_amount=None, query=None,
                            limit=None, offset=0):
        """조건에 맞는 거래 목록 (최신순). query 는 띄어쓰기로 나눈 단어가 모두 들어간 내역만 찾습니다.
        각 단어는 메모, 카테고리, 결제수단, 금액, 날짜 중 하나에 들어 있으면 일치합니다."""
        where, params = ["TRUE"], []
        if start:
            where.append("t.date >= %s"); params.append(start)
        if end:
            where.append("t.date <= %s"); params.append(end)
        if type_:
            where.append("t.type = %s"); params.append(type_)
        if category_ids:
            where.append("t.category_id = ANY(%s)"); params.append(list(category_ids))
        if account_id:
            where.append("t.account_id = %s"); params.append(account_id)
        if min_amount is not None:
            where.append("t.amount >= %s"); params.append(min_amount)
        if max_amount is not None:
            where.append("t.amount <= %s"); params.append(max_amount)
        for word in (query or "").split():
            like = f"%{word}%"
            amount_like = f"%{word.replace(',', '').replace('원', '')}%"
            where.append("(t.memo ILIKE %s OR c.name ILIKE %s OR a.name ILIKE %s"
                         " OR t.amount::text LIKE %s OR t.date::text LIKE %s OR t.type = %s)")
            params += [like, like, like, amount_like, like, word]
        base = f"""
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            JOIN accounts a ON a.id = t.account_id
            WHERE {' AND '.join(where)}
        """
        totals = self.one(
            "SELECT COUNT(*) AS count,"
            " COALESCE(SUM(CASE WHEN t.type='수입' THEN t.amount END), 0) AS income,"
            " COALESCE(SUM(CASE WHEN t.type='지출' THEN t.amount END), 0) AS expense " + base,
            params)
        sql = ("SELECT t.*, c.name AS category, a.name AS account " + base
               + " ORDER BY t.date DESC, t.id DESC")
        page_params = list(params)
        if limit:
            sql += " LIMIT %s OFFSET %s"
            page_params += [limit, offset]
        return self.q(sql, page_params), totals

    # ------------------------------------------------------------ 통계
    def month_summary(self, month):
        row = self.one(
            """
            SELECT COALESCE(SUM(CASE WHEN type='수입' THEN amount END), 0) AS income,
                   COALESCE(SUM(CASE WHEN type='지출' THEN amount END), 0) AS expense
            FROM transactions WHERE to_char(date, 'YYYY-MM') = %s
            """, (month,))
        return {"income": row["income"], "expense": row["expense"],
                "net": row["income"] - row["expense"]}

    def expense_between(self, start, end):
        return self.one(
            "SELECT COALESCE(SUM(amount), 0) AS n FROM transactions"
            " WHERE type='지출' AND date BETWEEN %s AND %s", (start, end))["n"]

    def category_totals(self, month, type_=EXPENSE):
        return self.q(
            """
            SELECT c.id, c.name, SUM(t.amount) AS total
            FROM transactions t JOIN categories c ON c.id = t.category_id
            WHERE to_char(t.date, 'YYYY-MM') = %s AND t.type = %s
            GROUP BY c.id, c.name ORDER BY total DESC
            """, (month, type_))

    def monthly_trend(self, end_month, count=6):
        """end_month 를 포함한 최근 count 개월의 수입/지출"""
        months = [shift_month(end_month, -k) for k in range(count - 1, -1, -1)]
        rows = self.q(
            """
            SELECT to_char(date, 'YYYY-MM') AS month,
                   COALESCE(SUM(CASE WHEN type='수입' THEN amount END), 0) AS income,
                   COALESCE(SUM(CASE WHEN type='지출' THEN amount END), 0) AS expense
            FROM transactions WHERE to_char(date, 'YYYY-MM') = ANY(%s)
            GROUP BY 1
            """, (months,))
        by_month = {r["month"]: r for r in rows}
        return [{"month": m, "income": by_month.get(m, {}).get("income", 0),
                 "expense": by_month.get(m, {}).get("expense", 0)} for m in months]

    # ------------------------------------------------------------ 예산
    def set_budget(self, category_id, month, limit_amount):
        self.conn.execute(
            "INSERT INTO budgets(category_id, month, limit_amount) VALUES (%s, %s, %s)"
            " ON CONFLICT (category_id, month) DO UPDATE SET limit_amount = EXCLUDED.limit_amount",
            (category_id, validate_month(month), int(limit_amount)))

    def delete_budget(self, budget_id):
        self.conn.execute("DELETE FROM budgets WHERE id=%s", (budget_id,))

    def copy_budgets(self, from_month, to_month):
        """지난달 예산을 이번 달로 복사 (이미 있는 카테고리는 건너뜀)"""
        cur = self.conn.execute(
            "INSERT INTO budgets(category_id, month, limit_amount)"
            " SELECT category_id, %s, limit_amount FROM budgets WHERE month=%s"
            " ON CONFLICT (category_id, month) DO NOTHING",
            (validate_month(to_month), from_month))
        return cur.rowcount

    def budget_status(self, month):
        return self.q(
            """
            SELECT b.id, b.category_id, c.name, b.limit_amount,
                   COALESCE((SELECT SUM(amount) FROM transactions t
                             WHERE t.category_id = b.category_id AND t.type='지출'
                               AND to_char(t.date, 'YYYY-MM') = b.month), 0) AS spent
            FROM budgets b JOIN categories c ON c.id = b.category_id
            WHERE b.month = %s ORDER BY c.id
            """, (month,))

    # ------------------------------------------------------------ 고정 지출/수입
    def get_recurring(self):
        return self.q(
            """
            SELECT r.*, c.name AS category, a.name AS account
            FROM recurring r
            JOIN categories c ON c.id = r.category_id
            JOIN accounts a ON a.id = r.account_id
            ORDER BY r.day, r.id
            """)

    def add_recurring(self, day, type_, amount, category_id, account_id, memo=""):
        return self.one(
            "INSERT INTO recurring(day, type, amount, category_id, account_id, memo)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (int(day), type_, int(amount), category_id, account_id, memo.strip()))["id"]

    def delete_recurring(self, rec_id):
        self.conn.execute("DELETE FROM recurring WHERE id=%s", (rec_id,))

    def apply_recurring(self, today=None):
        """오늘까지 도래한 고정 항목을 이번 달 내역으로 자동 등록합니다. (한 달에 한 번)"""
        today = today or date.today()
        month = today.strftime("%Y-%m")
        added = 0
        # FOR UPDATE: 여러 요청이 동시에 들어와도 두 번 등록되지 않도록 잠금
        for r in self.q("SELECT * FROM recurring WHERE last_applied_month < %s FOR UPDATE",
                        (month,)):
            day = min(r["day"], last_day_of_month(today.year, today.month))
            if today.day < day:
                continue
            self.conn.execute(
                "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (f"{month}-{day:02d}", r["type"], r["amount"], r["category_id"],
                 r["account_id"], (r["memo"] or "") + " [자동]"))
            self.conn.execute("UPDATE recurring SET last_applied_month=%s WHERE id=%s",
                              (month, r["id"]))
            added += 1
        return added

    # ------------------------------------------------------------ CSV
    CSV_HEADER = ["날짜", "구분", "금액", "카테고리", "결제수단", "메모"]

    def export_csv(self, rows):
        buf = io.StringIO()
        buf.write("﻿")  # 엑셀에서 한글이 깨지지 않도록 BOM
        w = csv.writer(buf)
        w.writerow(self.CSV_HEADER)
        for r in rows:
            w.writerow([r["date"], r["type"], r["amount"], r["category"], r["account"], r["memo"]])
        return buf.getvalue()

    def import_csv(self, text):
        """export_csv 와 같은 형식의 CSV. 없는 카테고리/결제수단은 새로 만듭니다."""
        ok, errors = 0, []
        reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
        for line_no, row in enumerate(reader, start=2):
            try:
                with self.conn.transaction():  # 한 줄이 실패해도 나머지는 저장
                    type_ = (row.get("구분") or "").strip()
                    if type_ not in TYPES:
                        raise ValueError("구분은 수입/지출이어야 합니다")
                    cat_id = self._get_or_create_category(row["카테고리"], type_)
                    acc_id = self._get_or_create_account(row["결제수단"])
                    self.conn.execute(
                        "INSERT INTO transactions(date, type, amount, category_id, account_id, memo)"
                        " VALUES (%s, %s, %s, %s, %s, %s)",
                        (validate_date(row["날짜"].strip()), type_, parse_amount(row["금액"]),
                         cat_id, acc_id, (row.get("메모") or "").strip()))
                ok += 1
            except (KeyError, ValueError, AttributeError, psycopg.Error) as e:
                errors.append(f"{line_no}번째 줄: {e}")
        return ok, errors

    def _get_or_create_category(self, name, type_):
        name = name.strip()
        row = self.one("SELECT id FROM categories WHERE name=%s AND type=%s", (name, type_))
        if row:
            return row["id"]
        return self.add_category(name, type_)["id"]

    def _get_or_create_account(self, name):
        name = name.strip()
        row = self.one("SELECT id FROM accounts WHERE name=%s", (name,))
        if row:
            return row["id"]
        return self.add_account(name)["id"]

    def clear_all_data(self):
        """거래, 예산, 고정 항목을 모두 지웁니다. (카테고리/결제수단은 유지)"""
        self.conn.execute("DELETE FROM transactions")
        self.conn.execute("DELETE FROM budgets")
        self.conn.execute("DELETE FROM recurring")
