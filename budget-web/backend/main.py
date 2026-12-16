"""가계부 API (FastAPI)

로컬 실행:  uvicorn backend.main:app --reload --port 8000
Vercel 에서는 api/index.py 가 이 app 을 불러 씁니다.
"""
from datetime import date
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from . import sample_data
from .db import EXPENSE, connect, month_range_end, shift_month, validate_month

app = FastAPI(title="가계부 API")

TxType = Literal["수입", "지출"]


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(psycopg.errors.UniqueViolation)
async def unique_error_handler(request: Request, exc):
    return JSONResponse(status_code=409, content={"detail": "같은 이름이 이미 있어요."})


@app.exception_handler(psycopg.errors.ForeignKeyViolation)
async def fk_error_handler(request: Request, exc):
    return JSONResponse(status_code=400, content={"detail": "없는 카테고리나 결제수단이에요."})


def _month(month: str | None) -> str:
    return validate_month(month) if month else date.today().strftime("%Y-%m")


# ---------------------------------------------------------------- 공통
@app.get("/api/health")
def health():
    with connect() as db:
        db.one("SELECT 1 AS ok")
    return {"ok": True}


@app.get("/api/meta")
def meta():
    """카테고리·결제수단(잔액 포함). 첫 접속 때 기본값을 만들고, 도래한 고정 항목을 등록합니다."""
    with connect() as db:
        db.ensure_defaults()
        applied = db.apply_recurring()
        return {"categories": db.get_categories(), "accounts": db.account_balances(),
                "applied_recurring": applied, "today": date.today().isoformat()}


# ---------------------------------------------------------------- 홈 / 통계
@app.get("/api/dashboard")
def dashboard(month: str | None = None):
    month = _month(month)
    today = date.today()
    prev = shift_month(month, -1)
    # 이번 달이면 지난달 같은 기간끼리 비교
    if month == today.strftime("%Y-%m"):
        prev_last_day = int(month_range_end(prev)[-2:])
        prev_end = f"{prev}-{min(today.day, prev_last_day):02d}"
        compare_label = "지난달 같은 기간보다"
    else:
        prev_end, compare_label = month_range_end(prev), "지난달보다"
    with connect() as db:
        budgets = db.budget_status(month)
        recent, _ = db.search_transactions(start=f"{month}-01", end=month_range_end(month), limit=6)
        return {
            "month": month,
            "summary": db.month_summary(month),
            "prev_expense": db.expense_between(f"{prev}-01", prev_end),
            "compare_label": compare_label,
            "budget_limit": sum(b["limit_amount"] for b in budgets),
            "budget_spent": sum(b["spent"] for b in budgets),
            "assets": sum(a["balance"] for a in db.account_balances()),
            "recent": recent,
            "category_totals": db.category_totals(month, EXPENSE),
        }


@app.get("/api/stats")
def stats(month: str | None = None, type: TxType = EXPENSE, months: int = Query(6, ge=1, le=24)):
    month = _month(month)
    with connect() as db:
        return {"month": month, "category_totals": db.category_totals(month, type),
                "trend": db.monthly_trend(month, months), "summary": db.month_summary(month)}


# ---------------------------------------------------------------- 거래 내역
class TxIn(BaseModel):
    date: str
    type: TxType
    amount: int = Field(gt=0)
    category_id: int
    account_id: int
    memo: str = ""


def _search_args(start, end, type, category_ids, account_id, min_amount, max_amount, q):
    return dict(start=start, end=end, type_=type,
                category_ids=[int(x) for x in category_ids.split(",") if x] if category_ids else None,
                account_id=account_id, min_amount=min_amount, max_amount=max_amount, query=q)


@app.get("/api/transactions")
def list_transactions(start: str | None = None, end: str | None = None, type: TxType | None = None,
                      category_ids: str | None = None, account_id: int | None = None,
                      min_amount: int | None = None, max_amount: int | None = None,
                      q: str | None = None, limit: int = Query(80, ge=1, le=500),
                      offset: int = Query(0, ge=0)):
    args = _search_args(start, end, type, category_ids, account_id, min_amount, max_amount, q)
    with connect() as db:
        rows, totals = db.search_transactions(**args, limit=limit, offset=offset)
        return {"rows": rows, **totals}


@app.post("/api/transactions")
def create_transaction(tx: TxIn):
    with connect() as db:
        tx_id = db.add_transaction(tx.date, tx.type, tx.amount, tx.category_id, tx.account_id, tx.memo)
        return {"id": tx_id, "budget_warning": _budget_warning(db, tx)}


@app.put("/api/transactions/{tx_id}")
def update_transaction(tx_id: int, tx: TxIn):
    with connect() as db:
        db.update_transaction(tx_id, tx.date, tx.type, tx.amount, tx.category_id, tx.account_id, tx.memo)
        return {"id": tx_id, "budget_warning": _budget_warning(db, tx)}


@app.delete("/api/transactions/{tx_id}")
def delete_transaction(tx_id: int):
    with connect() as db:
        db.delete_transaction(tx_id)
    return {"ok": True}


def _budget_warning(db, tx: TxIn):
    """지출을 저장한 뒤 그 카테고리 예산을 넘었거나 80% 이상이면 안내 문구를 돌려줍니다."""
    if tx.type != EXPENSE:
        return None
    month = tx.date[:7]
    b = next((b for b in db.budget_status(month) if b["category_id"] == tx.category_id), None)
    if not b:
        return None
    rate = b["spent"] / b["limit_amount"]
    if rate > 1:
        return f"{b['name']} 예산을 {b['spent'] - b['limit_amount']:,}원 넘었어요"
    if rate >= 0.8:
        return f"{b['name']} 예산의 {rate:.0%}를 썼어요"
    return None


@app.get("/api/export.csv")
def export_csv(start: str | None = None, end: str | None = None, type: TxType | None = None,
               category_ids: str | None = None, account_id: int | None = None,
               min_amount: int | None = None, max_amount: int | None = None, q: str | None = None):
    args = _search_args(start, end, type, category_ids, account_id, min_amount, max_amount, q)
    with connect() as db:
        rows, _ = db.search_transactions(**args)
        body = db.export_csv(rows)
    return Response(body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="budget.csv"'})


@app.post("/api/import")
async def import_csv(file: UploadFile):
    raw = await file.read()
    if len(raw) > 2_000_000:
        raise HTTPException(413, "파일이 너무 커요 (2MB 까지).")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp949")  # 엑셀에서 저장한 CSV
    with connect() as db:
        ok, errors = db.import_csv(text)
    return {"ok": ok, "errors": errors[:20], "error_count": len(errors)}


# ---------------------------------------------------------------- 카테고리 / 결제수단
class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    type: TxType


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    initial_balance: int = 0


@app.post("/api/categories")
def create_category(c: CategoryIn):
    with connect() as db:
        return db.add_category(c.name, c.type)


@app.patch("/api/categories/{cat_id}")
def rename_category(cat_id: int, c: NameIn):
    with connect() as db:
        db.rename_category(cat_id, c.name)
    return {"ok": True}


@app.delete("/api/categories/{cat_id}")
def delete_category(cat_id: int):
    with connect() as db:
        db.delete_category(cat_id)
    return {"ok": True}


@app.post("/api/accounts")
def create_account(a: AccountIn):
    with connect() as db:
        return db.add_account(a.name, a.initial_balance)


@app.put("/api/accounts/{acc_id}")
def update_account(acc_id: int, a: AccountIn):
    with connect() as db:
        db.update_account(acc_id, a.name, a.initial_balance)
    return {"ok": True}


@app.delete("/api/accounts/{acc_id}")
def delete_account(acc_id: int):
    with connect() as db:
        db.delete_account(acc_id)
    return {"ok": True}


# ---------------------------------------------------------------- 예산
class BudgetIn(BaseModel):
    category_id: int
    month: str
    limit_amount: int = Field(gt=0)


class CopyIn(BaseModel):
    from_month: str
    to_month: str


@app.get("/api/budgets")
def list_budgets(month: str | None = None):
    with connect() as db:
        return db.budget_status(_month(month))


@app.put("/api/budgets")
def set_budget(b: BudgetIn):
    with connect() as db:
        db.set_budget(b.category_id, b.month, b.limit_amount)
    return {"ok": True}


@app.delete("/api/budgets/{budget_id}")
def delete_budget(budget_id: int):
    with connect() as db:
        db.delete_budget(budget_id)
    return {"ok": True}


@app.post("/api/budgets/copy")
def copy_budgets(c: CopyIn):
    with connect() as db:
        return {"copied": db.copy_budgets(c.from_month, c.to_month)}


# ---------------------------------------------------------------- 고정 지출/수입
class RecurringIn(BaseModel):
    day: int = Field(ge=1, le=31)
    type: TxType
    amount: int = Field(gt=0)
    category_id: int
    account_id: int
    memo: str = ""


@app.get("/api/recurring")
def list_recurring():
    with connect() as db:
        return db.get_recurring()


@app.post("/api/recurring")
def create_recurring(r: RecurringIn):
    with connect() as db:
        return {"id": db.add_recurring(r.day, r.type, r.amount, r.category_id, r.account_id, r.memo)}


@app.delete("/api/recurring/{rec_id}")
def delete_recurring(rec_id: int):
    with connect() as db:
        db.delete_recurring(rec_id)
    return {"ok": True}


@app.post("/api/recurring/apply")
def apply_recurring():
    with connect() as db:
        return {"added": db.apply_recurring()}


# ---------------------------------------------------------------- 데이터 관리
@app.post("/api/sample")
def reset_with_sample():
    """모든 거래·예산·고정 항목을 지우고 1년치 샘플 데이터로 채웁니다."""
    with connect() as db:
        db.ensure_defaults()
        n = sample_data.generate(db, reset=True)
    return {"added": n}
