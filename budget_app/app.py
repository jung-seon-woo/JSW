"""가계부 - 카드형(토스 스타일) UI, CustomTkinter

실행: python app.py
필요: pip install customtkinter
이전 화면은 app_classic.py 로 실행할 수 있습니다.
"""
import os
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, messagebox

import customtkinter as ctk
from customtkinter.windows.widgets.core_rendering import DrawEngine

from db import EXPENSE, INCOME, BudgetDB, parse_amount, validate_date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "budget.db")

# ---------------------------------------------------------------- 디자인 값
BG = "#F2F4F6"          # 앱 배경 (연회색)
CARD = "#FFFFFF"        # 카드
TEXT = "#191F28"        # 본문 글자
SUB = "#8B95A1"         # 보조 글자
SUB2 = "#4E5968"        # 진한 보조 글자
BLUE = "#3182F6"        # 포인트 색
BLUE_HOVER = "#1B64DA"
BLUE_LIGHT = "#E8F3FF"
RED = "#F04452"
ORANGE = "#FF9F00"
GRAY = "#F2F4F6"        # 회색 버튼/입력칸
GRAY_HOVER = "#E5E8EB"
HOVER = "#F9FAFB"       # 목록 줄에 마우스 올렸을 때
FONT = "맑은 고딕"
CAT_COLORS = ["#3182F6", "#FF8A3D", "#00C471", "#F04452", "#8B5CF6", "#00B8D9",
              "#FFB800", "#FF6B9D", "#5C7CFA", "#20C997", "#A0785A", "#868E96"]
WEEK = "월화수목금토일"
S = 1.0                 # 화면 배율 (App 시작 시 계산)
_fonts = {}


def F(size, bold=False):
    """CustomTkinter 위젯용 글꼴 (같은 글꼴은 재사용)"""
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = ctk.CTkFont(family=FONT, size=size, weight="bold" if bold else "normal")
    return _fonts[key]


def TF(size, bold=False):
    """일반 tkinter 위젯용 글꼴 (음수 = 픽셀 크기)"""
    return (FONT, -round(size * S), "bold" if bold else "normal")


def won(n, sign=None):
    s = f"{abs(n):,}원"
    if sign == INCOME:
        return "+" + s
    if sign == EXPENSE:
        return "-" + s
    return ("-" if n < 0 else "") + s


def shift_month(month, delta):
    y, m = map(int, month.split("-"))
    total = y * 12 + (m - 1) + delta
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def month_range(month):
    return f"{month}-01", f"{month}-31"


def korean_day(d):
    dt = date.fromisoformat(d)
    return f"{dt.month}월 {dt.day}일 {WEEK[dt.weekday()]}요일"


def clean_memo(memo):
    return (memo or "").replace(" [자동]", "").replace("[자동]", "").strip()


# ---------------------------------------------------------------- 공통 위젯
def card(parent, **kw):
    return ctk.CTkFrame(parent, fg_color=CARD, corner_radius=18, **kw)


def gray_button(parent, text, command, width=0, **kw):
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=kw.pop("height", 36),
                         corner_radius=10, fg_color=GRAY, hover_color=GRAY_HOVER,
                         text_color=TEXT, font=kw.pop("font", F(14, True)), **kw)


def blue_button(parent, text, command, width=0, **kw):
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=kw.pop("height", 36),
                         corner_radius=10, fg_color=BLUE, hover_color=BLUE_HOVER,
                         text_color="white", font=kw.pop("font", F(14, True)), **kw)


def segmented(parent, values, command=None, **kw):
    return ctk.CTkSegmentedButton(
        parent, values=values, command=command, height=kw.pop("height", 34),
        font=F(13, True), corner_radius=10, fg_color=GRAY, selected_color=CARD,
        selected_hover_color=CARD, unselected_color=GRAY, unselected_hover_color=GRAY_HOVER,
        text_color=TEXT, **kw)


def option_menu(parent, values, command=None, width=140):
    return ctk.CTkOptionMenu(parent, values=values, command=command, width=width, height=34,
                             corner_radius=10, fg_color=GRAY, button_color=GRAY,
                             button_hover_color=GRAY_HOVER, text_color=TEXT, font=F(13, True),
                             dropdown_font=F(13), dropdown_fg_color=CARD, dropdown_text_color=TEXT,
                             dropdown_hover_color=GRAY)


def entry(parent, placeholder="", width=140, height=38, size=14, **kw):
    return ctk.CTkEntry(parent, placeholder_text=placeholder, width=width, height=height,
                        corner_radius=10, border_width=0, fg_color=GRAY, text_color=TEXT,
                        placeholder_text_color=SUB, font=F(size, kw.pop("bold", False)), **kw)


def title_label(parent, text, size=18):
    return ctk.CTkLabel(parent, text=text, font=F(size, True), text_color=TEXT, anchor="w")


def avatar(parent, text, color, bg, size=40):
    """카테고리 첫 글자가 들어간 동그란 아이콘"""
    s = round(size * S)
    c = ctk.CTkCanvas(parent, width=s, height=s, bg=bg, highlightthickness=0, bd=0)
    # CustomTkinter의 그리기 엔진을 쓰면 원 테두리가 매끄럽게(안티앨리어싱) 그려짐
    DrawEngine(c).draw_rounded_rect_with_border(s, s, s / 2, 0)
    c.itemconfig("inner_parts", fill=color, outline=color)
    c.create_text(s / 2, s / 2, text=text[:1], fill="white", font=TF(size * 0.4, True))
    return c


def hoverable(widgets, on_click, normal=CARD, hover=HOVER):
    """여러 위젯을 한 덩어리 버튼처럼: 마우스를 올리면 배경색 변경, 클릭하면 on_click"""
    def paint(color):
        for w in widgets:
            try:
                w.configure(bg=color)
            except tk.TclError:
                pass
    for w in widgets:
        w.bind("<Enter>", lambda e: paint(hover))
        w.bind("<Leave>", lambda e: paint(normal))
        w.bind("<Button-1>", lambda e: on_click())
        try:
            w.configure(cursor="hand2")
        except tk.TclError:
            pass


def tx_row(parent, app, r, show_date=False):
    """거래 한 줄: (아이콘) 메모 / 카테고리·결제수단        금액"""
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill="x")
    av = avatar(row, r["category"], app.cat_color(r["category_id"]), CARD)
    av.pack(side="left", padx=(14, 12), pady=7)
    mid = tk.Frame(row, bg=CARD)
    mid.pack(side="left", fill="x", expand=True)
    memo = clean_memo(r["memo"])
    t1 = tk.Label(mid, text=memo or r["category"], bg=CARD, fg=TEXT, font=TF(15, True), anchor="w")
    t1.pack(fill="x")
    sub = [r["category"], r["account"]]
    if show_date:
        sub.insert(0, r["date"][5:].replace("-", "."))
    if "[자동]" in (r["memo"] or ""):
        sub.append("자동")
    t2 = tk.Label(mid, text="  ·  ".join(sub), bg=CARD, fg=SUB, font=TF(12), anchor="w")
    t2.pack(fill="x")
    is_inc = r["type"] == INCOME
    amt = tk.Label(row, text=won(r["amount"], r["type"]), bg=CARD, fg=BLUE if is_inc else TEXT,
                   font=TF(15, True))
    amt.pack(side="right", padx=16)
    hoverable([row, av, mid, t1, t2, amt], lambda: app.edit_tx(r["id"]))
    return row


def clear_entry(e):
    """입력칸 비우고 안내 문구(placeholder) 다시 보이기"""
    e.delete(0, "end")
    if hasattr(e, "_activate_placeholder"):
        e._activate_placeholder()


def clear(frame):
    for w in frame.winfo_children():
        w.destroy()


def scroll_top(scroll_frame):
    try:
        scroll_frame._parent_canvas.yview_moveto(0)
    except AttributeError:
        pass


# ======================================================================
#  대화상자
# ======================================================================
class Dialog(ctk.CTkToplevel):
    def __init__(self, app, title, width=440):
        super().__init__(app, fg_color=CARD)
        self.app = app
        self.result = None
        self.title(title)
        self.resizable(False, False)
        self.transient(app)
        self.body = ctk.CTkFrame(self, fg_color=CARD, width=width)
        self.body.pack(fill="both", expand=True, padx=26, pady=22)
        title_label(self.body, title, 21).pack(fill="x", pady=(0, 14))
        self.error = ctk.CTkLabel(self.body, text="", text_color=RED, font=F(13), anchor="w")
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(120, self._grab)

    def _grab(self):
        # CTkToplevel은 바로 grab하면 오류가 나는 경우가 있어 살짝 늦게 실행
        try:
            self.lift()
            self.focus_force()
            self.grab_set()
        except tk.TclError:
            pass

    def field_label(self, text):
        ctk.CTkLabel(self.body, text=text, font=F(13, True), text_color=SUB2,
                     anchor="w").pack(fill="x", pady=(10, 4))

    def add_buttons(self, on_ok, ok_text="저장", on_danger=None, danger_text="삭제"):
        self.error.pack(fill="x", pady=(8, 0))
        bar = ctk.CTkFrame(self.body, fg_color="transparent")
        bar.pack(fill="x", pady=(14, 0))
        if on_danger:
            ctk.CTkButton(bar, text=danger_text, command=on_danger, width=70, height=44,
                          fg_color="transparent", hover_color="#FFF0F1", text_color=RED,
                          font=F(14, True), corner_radius=10).pack(side="left")
        blue_button(bar, ok_text, on_ok, width=110, height=44).pack(side="right")
        gray_button(bar, "취소", self.destroy, width=90, height=44).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: on_ok())
        self.update_idletasks()
        x = self.app.winfo_rootx() + (self.app.winfo_width() - self.winfo_reqwidth()) // 2
        y = self.app.winfo_rooty() + (self.app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def fail(self, msg):
        self.error.configure(text=msg)

    def show(self):
        self.app.wait_window(self)
        return self.result


class FormDialog(Dialog):
    """간단한 입력 폼. fields: [(key, 라벨, 'entry'|'option', 기본값, 선택지)]
    on_submit(values)이 ValueError를 내면 메시지를 보여주고 창을 유지합니다."""

    def __init__(self, app, title, fields, on_submit, on_delete=None, ok_text="저장"):
        super().__init__(app, title, width=380)
        self.on_submit = on_submit
        self.widgets = {}
        for key, label, kind, default, choices in fields:
            self.field_label(label)
            if kind == "option":
                w = option_menu(self.body, choices, width=330)
                w.set(default or choices[0])
            else:
                w = entry(self.body, choices or "", width=330, height=42)
                if default not in (None, ""):
                    w.insert(0, str(default))
            w.pack(fill="x")
            self.widgets[key] = w
        first = next((w for w in self.widgets.values() if isinstance(w, ctk.CTkEntry)), None)
        if first:
            self.after(200, first.focus_set)

        def delete():
            if messagebox.askyesno("삭제", "정말 삭제할까요?", parent=self):
                try:
                    on_delete()
                except ValueError as e:
                    return self.fail(str(e))
                self.result = "deleted"
                self.destroy()

        self.add_buttons(self._ok, ok_text, delete if on_delete else None)

    def _ok(self):
        values = {k: w.get().strip() for k, w in self.widgets.items()}
        try:
            self.on_submit(values)
        except ValueError as e:
            return self.fail(str(e))
        except Exception as e:  # DB 중복 등
            return self.fail("이미 같은 이름이 있어요." if "UNIQUE" in str(e) else str(e))
        self.result = "saved"
        self.destroy()


class TransactionDialog(Dialog):
    def __init__(self, app, tx=None):
        super().__init__(app, "내역 수정" if tx else "내역 추가", width=460)
        self.db = app.db
        self.tx = tx
        self.cat_id = tx["category_id"] if tx else None
        self.cat_buttons = {}

        # 구분
        self.type_seg = segmented(self.body, [EXPENSE, INCOME], command=lambda v: self._build_cats(),
                                  height=40)
        self.type_seg.set(tx["type"] if tx else EXPENSE)
        self.type_seg.pack(fill="x")

        # 금액
        self.field_label("금액")
        self.amount = entry(self.body, "얼마인가요?", height=58, size=26, bold=True)
        self.amount.pack(fill="x")
        if tx:
            self.amount.insert(0, f"{tx['amount']:,}")
        self.amount.bind("<KeyRelease>", self._format_amount)
        quick = ctk.CTkFrame(self.body, fg_color="transparent")
        quick.pack(fill="x", pady=(6, 0))
        for label, val in (("+1천", 1000), ("+1만", 10000), ("+5만", 50000), ("+10만", 100000)):
            gray_button(quick, label, lambda v=val: self._add_amount(v), width=70, height=30,
                        font=F(12, True)).pack(side="left", padx=(0, 6))
        gray_button(quick, "지우기", lambda: self.amount.delete(0, "end"), width=60, height=30,
                    font=F(12, True)).pack(side="right")

        # 카테고리
        self.field_label("카테고리")
        self.cat_frame = ctk.CTkFrame(self.body, fg_color="transparent")
        self.cat_frame.pack(fill="x")

        # 날짜
        self.field_label("날짜")
        drow = ctk.CTkFrame(self.body, fg_color="transparent")
        drow.pack(fill="x")
        self.date = entry(drow, "YYYY-MM-DD", width=200, height=40)
        self.date.insert(0, tx["date"] if tx else date.today().isoformat())
        self.date.pack(side="left")
        for label, delta in (("오늘", 0), ("어제", 1)):
            gray_button(drow, label, lambda d=delta: self._set_date(d), width=56,
                        height=40).pack(side="left", padx=(6, 0))

        # 결제수단
        self.field_label("결제수단")
        self.accounts = {a["name"]: a["id"] for a in self.db.get_accounts()}
        names = list(self.accounts)
        if len(names) <= 5:
            self.acc = segmented(self.body, names, height=38)
        else:
            self.acc = option_menu(self.body, names, width=400)
        self.acc.pack(fill="x")
        if tx:
            self.acc.set(next(n for n, i in self.accounts.items() if i == tx["account_id"]))
        elif names:
            self.acc.set(names[0])

        # 메모
        self.field_label("메모")
        self.memo = entry(self.body, "어디에 썼나요? (선택)", height=40)
        self.memo.pack(fill="x")
        if tx and tx["memo"]:
            self.memo.insert(0, tx["memo"])

        self._build_cats()
        self.add_buttons(self._save, on_danger=self._delete if tx else None)
        self.after(200, self.amount.focus_set)

    def _format_amount(self, event=None):
        digits = "".join(ch for ch in self.amount.get() if ch.isdigit())
        text = f"{int(digits):,}" if digits else ""
        if text != self.amount.get():
            self.amount.delete(0, "end")
            self.amount.insert(0, text)

    def _add_amount(self, v):
        digits = "".join(ch for ch in self.amount.get() if ch.isdigit())
        self.amount.delete(0, "end")
        self.amount.insert(0, f"{int(digits or 0) + v:,}")

    def _set_date(self, days_ago):
        self.date.delete(0, "end")
        self.date.insert(0, (date.today() - timedelta(days=days_ago)).isoformat())

    def _build_cats(self):
        clear(self.cat_frame)
        self.cat_buttons = {}
        cats = self.db.get_categories(self.type_seg.get())
        ids = [c["id"] for c in cats]
        if self.cat_id not in ids:
            self.cat_id = ids[0] if ids else None
        for i, c in enumerate(cats):
            b = ctk.CTkButton(self.cat_frame, text=c["name"], height=34, width=96, corner_radius=17,
                              font=F(13, True), command=lambda cid=c["id"]: self._pick_cat(cid))
            b.grid(row=i // 4, column=i % 4, padx=(0, 6), pady=3, sticky="ew")
            self.cat_buttons[c["id"]] = b
        self._pick_cat(self.cat_id)

    def _pick_cat(self, cid):
        self.cat_id = cid
        for i, b in self.cat_buttons.items():
            on = i == cid
            b.configure(fg_color=BLUE if on else GRAY, hover_color=BLUE_HOVER if on else GRAY_HOVER,
                        text_color="white" if on else TEXT)

    def _save(self):
        try:
            amount = parse_amount(self.amount.get())
        except ValueError:
            return self.fail("금액을 입력해 주세요.")
        try:
            d = validate_date(self.date.get().strip())
        except ValueError:
            return self.fail("날짜는 2026-12-16 처럼 입력해 주세요.")
        if not self.cat_id or self.acc.get() not in self.accounts:
            return self.fail("카테고리와 결제수단을 골라 주세요.")
        args = (d, self.type_seg.get(), amount, self.cat_id, self.accounts[self.acc.get()],
                self.memo.get())
        if self.tx:
            self.db.update_transaction(self.tx["id"], *args)
        else:
            self.db.add_transaction(*args)
        self.result = ("saved", self.type_seg.get(), self.cat_id, d[:7])
        self.destroy()

    def _delete(self):
        if messagebox.askyesno("삭제", "이 내역을 삭제할까요?", parent=self):
            self.db.delete_transaction(self.tx["id"])
            self.result = ("deleted",)
            self.destroy()


# ======================================================================
#  페이지: 홈
# ======================================================================
class HomePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.db = app, app.db

        hero = card(self)
        hero.pack(fill="x")
        self.hero_sub = ctk.CTkLabel(hero, font=F(15), text_color=SUB2, anchor="w")
        self.hero_sub.pack(fill="x", padx=28, pady=(24, 0))
        self.hero_amt = ctk.CTkLabel(hero, font=F(38, True), text_color=TEXT, anchor="w")
        self.hero_amt.pack(fill="x", padx=28)
        self.hero_cmp = ctk.CTkLabel(hero, font=F(14, True), text_color=SUB, anchor="w")
        self.hero_cmp.pack(fill="x", padx=28, pady=(0, 22))

        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.pack(fill="x", pady=14)
        self.stat_labels = []
        for i, name in enumerate(("수입", "지출", "남은 예산", "총 자산")):
            stats.columnconfigure(i, weight=1, uniform="s")
            c = card(stats)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 7, 0 if i == 3 else 7))
            ctk.CTkLabel(c, text=name, font=F(13, True), text_color=SUB, anchor="w").pack(
                fill="x", padx=20, pady=(16, 0))
            v = ctk.CTkLabel(c, font=F(20, True), text_color=TEXT, anchor="w")
            v.pack(fill="x", padx=20, pady=(0, 16))
            self.stat_labels.append(v)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="both", expand=True)
        bottom.columnconfigure(0, weight=3, uniform="b")
        bottom.columnconfigure(1, weight=2, uniform="b")
        bottom.rowconfigure(0, weight=1)

        recent = card(bottom)
        recent.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        head = ctk.CTkFrame(recent, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(18, 6))
        title_label(head, "최근 내역").pack(side="left")
        ctk.CTkButton(head, text="전체 보기 ›", width=80, height=28, fg_color="transparent",
                      hover_color=GRAY, text_color=SUB, font=F(13, True),
                      command=lambda: app.show("내역")).pack(side="right")
        self.recent_box = tk.Frame(recent, bg=CARD)
        self.recent_box.pack(fill="both", expand=True, padx=6, pady=(0, 12))

        cats = card(bottom)
        cats.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        title_label(cats, "어디에 많이 썼을까?").pack(fill="x", padx=20, pady=(18, 10))
        self.cat_box = ctk.CTkFrame(cats, fg_color="transparent")
        self.cat_box.pack(fill="both", expand=True, padx=20, pady=(0, 16))

    def refresh(self):
        month = self.app.month
        mm = int(month[5:])
        s = self.db.month_summary(month)
        self.hero_sub.configure(text=f"{mm}월에 쓴 돈")
        self.hero_amt.configure(text=won(s["expense"]))

        # 지난달 비교 (이번 달이면 같은 기간끼리 비교)
        prev = shift_month(month, -1)
        today = date.today()
        if month == today.strftime("%Y-%m"):
            end = f"{prev}-{today.day:02d}"
            label = "지난달 같은 기간보다"
        else:
            end = f"{prev}-31"
            label = "지난달보다"
        prev_exp = sum(r["amount"] for r in
                       self.db.search_transactions(start=f"{prev}-01", end=end, type_=EXPENSE))
        diff = s["expense"] - prev_exp
        if prev_exp == 0:
            self.hero_cmp.configure(text="지난달 기록이 없어요", text_color=SUB)
        elif diff > 0:
            self.hero_cmp.configure(text=f"{label} {won(diff)} 더 썼어요", text_color=RED)
        else:
            self.hero_cmp.configure(text=f"{label} {won(-diff)} 덜 썼어요", text_color=BLUE)

        budgets = self.db.budget_status(month)
        limit = sum(b["limit_amount"] for b in budgets)
        spent = sum(b["spent"] for b in budgets)
        assets = sum(a["balance"] for a in self.db.account_balances())
        vals = [(won(s["income"]), BLUE), (won(s["expense"]), TEXT),
                ((won(limit - spent), RED if spent > limit else TEXT) if limit else ("예산 없음", SUB)),
                (won(assets), TEXT)]
        for lbl, (text, color) in zip(self.stat_labels, vals):
            lbl.configure(text=text, text_color=color)

        clear(self.recent_box)
        rows = self.db.search_transactions(*month_range(month))[:6]
        if not rows:
            tk.Label(self.recent_box, text="이번 달 내역이 없어요", bg=CARD, fg=SUB,
                     font=TF(14)).pack(pady=40)
        for r in rows:
            tx_row(self.recent_box, self.app, r, show_date=True)

        clear(self.cat_box)
        data = self.db.category_totals(month, EXPENSE)
        total = sum(r["total"] for r in data) or 1
        if not data:
            ctk.CTkLabel(self.cat_box, text="지출 내역이 없어요", text_color=SUB, font=F(14)).pack(pady=40)
        for r in data[:6]:
            row = ctk.CTkFrame(self.cat_box, fg_color="transparent")
            row.pack(fill="x", pady=5)
            avatar(row, r["name"], self.app.cat_color(r["id"]), CARD, size=34).pack(side="left", padx=(0, 10))
            right = ctk.CTkFrame(row, fg_color="transparent")
            right.pack(side="left", fill="x", expand=True)
            top = ctk.CTkFrame(right, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(top, text=r["name"], font=F(14, True), text_color=TEXT, height=20).pack(side="left")
            ctk.CTkLabel(top, text=f"{r['total'] / total:.0%}", font=F(13), text_color=SUB,
                         height=20).pack(side="left", padx=6)
            ctk.CTkLabel(top, text=won(r["total"]), font=F(14, True), text_color=TEXT,
                         height=20).pack(side="right")
            bar = ctk.CTkProgressBar(right, height=7, corner_radius=4, fg_color=GRAY,
                                     progress_color=self.app.cat_color(r["id"]))
            bar.pack(fill="x", pady=(4, 0))
            bar.set(r["total"] / total)


# ======================================================================
#  페이지: 내역 (검색)
# ======================================================================
class TxPage(ctk.CTkFrame):
    PAGE_SIZE = 80
    PERIODS = ["선택 월", "지난달", "3개월", "올해", "전체", "직접"]
    SORTS = ["최신순", "오래된순", "금액 큰 순", "금액 작은 순"]

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.db = app, app.db
        self.sel_cats = set()
        self.limit = self.PAGE_SIZE
        self._job = None
        self._rows = []

        top = card(self)
        top.pack(fill="x")
        self.search = entry(top, "🔍  메모, 카테고리, 결제수단, 금액, 날짜로 검색  (예: 커피 카카오, 50000, 12-25)",
                            height=50, size=15)
        self.search.pack(fill="x", padx=18, pady=(18, 10))
        self.search.bind("<KeyRelease>", lambda e: self._schedule())
        self.search.bind("<Escape>", lambda e: (self.search.delete(0, "end"), self.refresh()))
        self.search.bind("<FocusOut>", lambda e: self.search.get() or clear_entry(self.search))

        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=18)
        self.period = segmented(row, self.PERIODS, command=self._on_period)
        self.period.set("선택 월")
        self.period.pack(side="left")
        self.custom = ctk.CTkFrame(row, fg_color="transparent")
        self.start = entry(self.custom, "시작일", width=110, height=34, size=13)
        self.start.pack(side="left", padx=(8, 4))
        ctk.CTkLabel(self.custom, text="~", text_color=SUB).pack(side="left")
        self.end = entry(self.custom, "종료일", width=110, height=34, size=13)
        self.end.pack(side="left", padx=4)
        gray_button(self.custom, "적용", self.refresh, width=50, height=34).pack(side="left")
        self.sort = option_menu(row, self.SORTS, command=lambda v: self.render(), width=130)
        self.sort.pack(side="right")

        row2 = ctk.CTkFrame(top, fg_color="transparent")
        row2.pack(fill="x", padx=18, pady=(8, 0))
        self.type_seg = segmented(row2, ["전체", EXPENSE, INCOME], command=lambda v: self.refresh())
        self.type_seg.set("전체")
        self.type_seg.pack(side="left")
        self.acc = option_menu(row2, ["모든 결제수단"], command=lambda v: self.refresh(), width=150)
        self.acc.pack(side="left", padx=8)
        self.min_amt = entry(row2, "최소 금액", width=100, height=34, size=13)
        self.min_amt.pack(side="left")
        ctk.CTkLabel(row2, text="~", text_color=SUB).pack(side="left", padx=4)
        self.max_amt = entry(row2, "최대 금액", width=100, height=34, size=13)
        self.max_amt.pack(side="left")
        for e in (self.min_amt, self.max_amt):
            e.bind("<Return>", lambda ev: self.refresh())
            e.bind("<FocusOut>", lambda ev: self.refresh())
        ctk.CTkButton(row2, text="↺ 초기화", width=80, height=34, fg_color="transparent",
                      hover_color=GRAY, text_color=SUB2, font=F(13, True),
                      command=self.reset).pack(side="right")

        self.chips = ctk.CTkScrollableFrame(top, orientation="horizontal", height=38, fg_color=CARD,
                                            scrollbar_fg_color=CARD, scrollbar_button_color=CARD,
                                            scrollbar_button_hover_color=GRAY_HOVER)
        self.chips.pack(fill="x", padx=12, pady=(8, 12))

        sumrow = ctk.CTkFrame(self, fg_color="transparent")
        sumrow.pack(fill="x", pady=(12, 6), padx=6)
        self.summary = ctk.CTkLabel(sumrow, font=F(14, True), text_color=SUB2, anchor="w")
        self.summary.pack(side="left")
        ctk.CTkButton(sumrow, text="CSV로 내보내기", width=110, height=28, fg_color="transparent",
                      hover_color=GRAY_HOVER, text_color=SUB, font=F(13, True),
                      command=self.export).pack(side="right")

        self.list = ctk.CTkScrollableFrame(self, fg_color=CARD, corner_radius=18,
                                           scrollbar_button_color=GRAY_HOVER)
        self.list.pack(fill="both", expand=True)

    # --- 조건 -----------------------------------------------------------
    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(300, self.refresh)

    def _on_period(self, value):
        if value == "직접":
            if not self.start.get():
                self.start.insert(0, f"{self.app.month}-01")
                self.end.insert(0, date.today().isoformat())
            self.custom.pack(side="left")
        else:
            self.custom.pack_forget()
        self.refresh()

    def _range(self):
        p, sel = self.period.get(), self.app.month
        if p == "선택 월":
            return month_range(sel)
        if p == "지난달":
            return month_range(shift_month(sel, -1))
        if p == "3개월":
            return f"{shift_month(sel, -2)}-01", f"{sel}-31"
        if p == "올해":
            return f"{sel[:4]}-01-01", f"{sel[:4]}-12-31"
        if p == "직접":
            return self.start.get().strip() or None, self.end.get().strip() or None
        return None, None

    @staticmethod
    def _int(text):
        t = text.replace(",", "").replace("원", "").strip()
        return int(t) if t.isdigit() else None

    def reset(self):
        self.focus_set()
        clear_entry(self.search)
        self.period.set("선택 월")
        self.custom.pack_forget()
        self.type_seg.set("전체")
        self.acc.set("모든 결제수단")
        for e in (self.min_amt, self.max_amt):
            clear_entry(e)
        self.sort.set("최신순")
        self.sel_cats.clear()
        self.refresh()

    def focus_search(self):
        self.search.focus_set()

    def current_rows(self):
        rows = self._rows
        if self.sel_cats:
            rows = [r for r in rows if r["category_id"] in self.sel_cats]
        s = self.sort.get()
        if s == "오래된순":
            rows = sorted(rows, key=lambda r: (r["date"], r["id"]))
        elif s == "금액 큰 순":
            rows = sorted(rows, key=lambda r: -r["amount"])
        elif s == "금액 작은 순":
            rows = sorted(rows, key=lambda r: r["amount"])
        return rows

    # --- 그리기 ---------------------------------------------------------
    def refresh(self):
        self._job = None
        accs = {a["name"]: a["id"] for a in self.db.get_accounts()}
        self.acc.configure(values=["모든 결제수단", *accs])
        if self.acc.get() not in accs:
            self.acc.set("모든 결제수단")
        start, end = self._range()
        type_ = self.type_seg.get()
        self._rows = self.db.search_transactions(
            start=start, end=end, type_=None if type_ == "전체" else type_,
            account_id=accs.get(self.acc.get()),
            min_amount=self._int(self.min_amt.get()), max_amount=self._int(self.max_amt.get()),
            query=self.search.get().strip() or None)
        self._build_chips()
        self.limit = self.PAGE_SIZE
        self.render()
        scroll_top(self.list)

    def _build_chips(self):
        clear(self.chips)
        counts = {}
        for r in self._rows:
            c = counts.setdefault(r["category_id"], [r["category"], 0, 0])
            c[1] += 1
            c[2] += r["amount"]
        self.sel_cats &= set(counts)
        items = sorted(counts.items(), key=lambda kv: -kv[1][2])

        def chip(text, on, cmd):
            ctk.CTkButton(self.chips, text=text, height=32, width=0, corner_radius=16,
                          font=F(13, True), command=cmd,
                          fg_color=BLUE if on else GRAY, hover_color=BLUE_HOVER if on else GRAY_HOVER,
                          text_color="white" if on else SUB2).pack(side="left", padx=3)

        chip(f"전체 {len(self._rows)}", not self.sel_cats, self._clear_cats)
        for cid, (name, cnt, _total) in items:
            chip(f"{name} {cnt}", cid in self.sel_cats, lambda c=cid: self._toggle_cat(c))

    def _toggle_cat(self, cid):
        self.sel_cats ^= {cid}
        self._build_chips()
        self.limit = self.PAGE_SIZE
        self.render()
        scroll_top(self.list)

    def _clear_cats(self):
        self.sel_cats.clear()
        self._build_chips()
        self.render()

    def render(self):
        clear(self.list)
        rows = self.current_rows()
        inc = sum(r["amount"] for r in rows if r["type"] == INCOME)
        exp = sum(r["amount"] for r in rows if r["type"] == EXPENSE)
        start, end = self._range()
        period = "전체 기간" if not start and not end else \
            f"{(start or '처음')} ~ {(end or '끝')}".replace("-31", "-말")
        self.summary.configure(text=f"{len(rows)}건   ·   수입 {won(inc)}   ·   지출 {won(exp)}"
                                    f"        {period}")

        if not rows:
            tk.Label(self.list, text="🔍", bg=CARD, fg=SUB, font=TF(36)).pack(pady=(70, 6))
            tk.Label(self.list, text="검색 결과가 없어요", bg=CARD, fg=SUB2, font=TF(16, True)).pack()
            tk.Label(self.list, text="기간을 '전체'로 바꾸거나 다른 검색어를 넣어 보세요",
                     bg=CARD, fg=SUB, font=TF(13)).pack(pady=4)
            return

        grouped = self.sort.get() in ("최신순", "오래된순")
        shown = rows[:self.limit]
        last_day = None
        day_sums = {}
        if grouped:
            for r in rows:
                d = day_sums.setdefault(r["date"], [0, 0])
                d[0 if r["type"] == INCOME else 1] += r["amount"]
        for r in shown:
            if grouped and r["date"] != last_day:
                last_day = r["date"]
                head = tk.Frame(self.list, bg=CARD)
                head.pack(fill="x", pady=(14 if r is not shown[0] else 6, 0))
                tk.Label(head, text=korean_day(r["date"]), bg=CARD, fg=SUB2,
                         font=TF(13, True)).pack(side="left", padx=16)
                d_inc, d_exp = day_sums[r["date"]]
                parts = [p for p in (won(d_inc, INCOME) if d_inc else "",
                                     won(d_exp, EXPENSE) if d_exp else "") if p]
                tk.Label(head, text="   ".join(parts), bg=CARD, fg=SUB,
                         font=TF(13)).pack(side="right", padx=16)
            tx_row(self.list, self.app, r, show_date=not grouped)

        if len(rows) > self.limit:
            gray_button(self.list, f"더 보기  ({len(rows) - self.limit}건 남음)", self._more,
                        height=42).pack(fill="x", padx=14, pady=14)

    def _more(self):
        self.limit += self.PAGE_SIZE
        self.render()

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV 파일", "*.csv")],
                                            initialfile=f"가계부_{self.app.month}.csv")
        if path:
            n = self.db.export_csv(path, self.current_rows())
            self.app.toast(f"{n}건을 내보냈어요")


# ======================================================================
#  페이지: 통계
# ======================================================================
class StatsPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.db = app, app.db
        self.columnconfigure(0, weight=1, uniform="c")
        self.columnconfigure(1, weight=1, uniform="c")
        self.rowconfigure(0, weight=1)

        left = card(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        head = ctk.CTkFrame(left, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(18, 0))
        title_label(head, "카테고리별").pack(side="left")
        self.kind = segmented(head, [EXPENSE, INCOME], command=lambda v: self.draw_pie())
        self.kind.set(EXPENSE)
        self.kind.pack(side="right")
        self.pie = tk.Canvas(left, bg=CARD, highlightthickness=0)
        self.pie.pack(fill="both", expand=True, padx=16, pady=16)

        right = card(self)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        title_label(right, "최근 6개월").pack(fill="x", padx=20, pady=(18, 0))
        self.bars = tk.Canvas(right, bg=CARD, highlightthickness=0)
        self.bars.pack(fill="both", expand=True, padx=16, pady=16)

        self.acc_row = ctk.CTkFrame(self, fg_color="transparent")
        self.acc_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(14, 0))

        self.pie.bind("<Configure>", lambda e: self.draw_pie())
        self.bars.bind("<Configure>", lambda e: self.draw_bars())

    def refresh(self):
        self.draw_pie()
        self.draw_bars()
        clear(self.acc_row)
        accs = self.db.account_balances()
        for i, a in enumerate(accs):
            self.acc_row.columnconfigure(i, weight=1, uniform="a")
            c = card(self.acc_row)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0 if i == len(accs) - 1 else 6))
            ctk.CTkLabel(c, text=a["name"], font=F(13, True), text_color=SUB, anchor="w").pack(
                fill="x", padx=18, pady=(14, 0))
            ctk.CTkLabel(c, text=won(a["balance"]), font=F(18, True),
                         text_color=RED if a["balance"] < 0 else TEXT, anchor="w").pack(
                fill="x", padx=18, pady=(0, 14))

    def draw_pie(self):
        c = self.pie
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 100 or h < 100:
            return
        kind = self.kind.get()
        data = self.db.category_totals(self.app.month, kind)
        total = sum(r["total"] for r in data)
        if not total:
            c.create_text(w / 2, h / 2, text="내역이 없어요", fill=SUB, font=TF(15))
            return
        size = min(w * 0.48, h * 0.9)
        x0, y0 = 10 * S, (h - size) / 2
        start = 90.0
        for r in data:
            extent = -359.99 * r["total"] / total
            c.create_arc(x0, y0, x0 + size, y0 + size, start=start, extent=extent,
                         fill=self.app.cat_color(r["id"]), outline=CARD, width=2, style=tk.PIESLICE)
            start += extent
        hole = size * 0.32
        cx, cy = x0 + size / 2, y0 + size / 2
        c.create_oval(cx - hole, cy - hole, cx + hole, cy + hole, fill=CARD, outline=CARD)
        c.create_text(cx, cy - 11 * S, text=f"총 {kind}", fill=SUB, font=TF(13, True))
        c.create_text(cx, cy + 10 * S, text=f"{total / 10000:,.0f}만원", fill=TEXT, font=TF(17, True))

        lx = x0 + size + 24 * S
        step = min(30 * S, (h - 20) / max(len(data), 1))
        ly = max(14 * S, h / 2 - step * len(data) / 2 + step / 2)
        for r in data:
            if ly > h - 8:
                break
            c.create_oval(lx, ly - 5 * S, lx + 10 * S, ly + 5 * S, fill=self.app.cat_color(r["id"]), outline="")
            c.create_text(lx + 18 * S, ly, anchor="w", text=r["name"], fill=TEXT, font=TF(13, True))
            c.create_text(w - 92 * S, ly, anchor="e", text=f"{r['total'] / total:.0%}", fill=SUB, font=TF(13))
            c.create_text(w - 6, ly, anchor="e", text=won(r["total"]), fill=TEXT, font=TF(13, True))
            ly += step

    def draw_bars(self):
        c = self.bars
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 100 or h < 100:
            return
        data = self.db.monthly_trend(self.app.month, 6)
        top_v = max([max(i, e) for _, i, e in data] + [1])
        left, right, top, bottom = 10 * S, 10 * S, 46 * S, h - 30 * S
        ch = bottom - top
        slot = (w - left - right) / len(data)
        bw = min(slot * 0.28, 26 * S)
        c.create_oval(w - 150 * S, 10 * S, w - 140 * S, 20 * S, fill="#B0D0FF", outline="")
        c.create_text(w - 134 * S, 15 * S, text="수입", anchor="w", fill=SUB2, font=TF(12))
        c.create_oval(w - 85 * S, 10 * S, w - 75 * S, 20 * S, fill=BLUE, outline="")
        c.create_text(w - 69 * S, 15 * S, text="지출", anchor="w", fill=SUB2, font=TF(12))
        for i, (mon, inc, exp) in enumerate(data):
            cx = left + slot * i + slot / 2
            current = mon == self.app.month
            for val, color, dx in ((inc, "#B0D0FF", -bw - 2), (exp, BLUE if current else "#6FA8F7", 2)):
                bh = max(ch * val / top_v, 2 if val else 0)
                if bh:
                    c.create_rectangle(cx + dx, bottom - bh, cx + dx + bw, bottom, fill=color, outline="")
            c.create_text(cx + 2 + bw / 2, bottom - ch * exp / top_v - 10 * S,
                          text=f"{exp / 10000:,.0f}만", fill=TEXT if current else SUB, font=TF(11, current))
            c.create_text(cx, bottom + 15 * S, text=f"{int(mon[5:])}월", fill=TEXT if current else SUB,
                          font=TF(13, current))


# ======================================================================
#  페이지: 예산
# ======================================================================
class BudgetPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.db = app, app.db

        top = card(self)
        top.pack(fill="x")
        inner = ctk.CTkFrame(top, fg_color="transparent")
        inner.pack(fill="x", padx=28, pady=22)
        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(side="right", anchor="n")
        blue_button(btns, "+ 예산 추가", self.add_budget, width=110).pack(side="left", padx=4)
        gray_button(btns, "지난달 예산 복사", self.copy_prev, width=130).pack(side="left")
        self.sub = ctk.CTkLabel(inner, font=F(15), text_color=SUB2, anchor="w")
        self.sub.pack(fill="x")
        self.big = ctk.CTkLabel(inner, font=F(32, True), text_color=TEXT, anchor="w")
        self.big.pack(fill="x")
        self.bar = ctk.CTkProgressBar(inner, height=14, corner_radius=7, fg_color=GRAY, progress_color=BLUE)
        self.bar.pack(fill="x", pady=(10, 4))
        self.detail = ctk.CTkLabel(inner, font=F(13), text_color=SUB, anchor="w")
        self.detail.pack(fill="x")

        self.list = ctk.CTkScrollableFrame(self, fg_color=CARD, corner_radius=18,
                                           scrollbar_button_color=GRAY_HOVER)
        self.list.pack(fill="both", expand=True, pady=(14, 0))

    def refresh(self):
        month = self.app.month
        mm = int(month[5:])
        rows = self.db.budget_status(month)
        limit = sum(b["limit_amount"] for b in rows)
        spent = sum(b["spent"] for b in rows)
        self.sub.configure(text=f"{mm}월 예산")
        if not limit:
            self.big.configure(text="아직 예산이 없어요", text_color=TEXT)
            self.bar.set(0)
            self.detail.configure(text="'+ 예산 추가'로 카테고리별 한 달 예산을 정해 보세요")
        else:
            left = limit - spent
            self.big.configure(text=f"{won(left)} 남았어요" if left >= 0 else f"{won(-left)} 넘게 썼어요",
                               text_color=TEXT if left >= 0 else RED)
            self.bar.set(min(spent / limit, 1))
            self.bar.configure(progress_color=self._color(spent / limit))
            self.detail.configure(text=f"예산 {won(limit)} 중 {won(spent)} 사용 ({spent / limit:.0%})")

        clear(self.list)
        if not rows:
            tk.Label(self.list, text="설정된 예산이 없어요", bg=CARD, fg=SUB, font=TF(15)).pack(pady=60)
        for b in rows:
            self._row(b)

    @staticmethod
    def _color(rate):
        return RED if rate > 1 else ORANGE if rate >= 0.8 else BLUE

    def _row(self, b):
        rate = b["spent"] / b["limit_amount"]
        row = tk.Frame(self.list, bg=CARD)
        row.pack(fill="x", pady=2)
        av = avatar(row, b["name"], self.app.cat_color(b["category_id"]), CARD, size=42)
        av.pack(side="left", padx=(16, 14), pady=12)
        mid = tk.Frame(row, bg=CARD)
        mid.pack(side="left", fill="x", expand=True, pady=10)
        top = tk.Frame(mid, bg=CARD)
        top.pack(fill="x")
        name = tk.Label(top, text=b["name"], bg=CARD, fg=TEXT, font=TF(15, True))
        name.pack(side="left")
        used = tk.Label(top, text=f"{won(b['spent'])} / {won(b['limit_amount'])}", bg=CARD, fg=SUB, font=TF(13))
        used.pack(side="left", padx=10)
        left = b["limit_amount"] - b["spent"]
        remain = tk.Label(top, text=f"{won(left)} 남음" if left >= 0 else f"{won(-left)} 초과",
                          bg=CARD, fg=RED if left < 0 else SUB2, font=TF(14, True))
        remain.pack(side="right")
        bar = ctk.CTkProgressBar(mid, height=8, corner_radius=4, fg_color=GRAY,
                                 progress_color=self._color(rate))
        bar.pack(fill="x", pady=(6, 0))
        bar.set(min(rate, 1))
        pct = tk.Label(row, text=f"{rate:.0%}", bg=CARD, fg=self._color(rate), font=TF(15, True), width=5)
        pct.pack(side="right", padx=(10, 16))
        hoverable([row, av, mid, top, name, used, remain, pct], lambda: self.edit_budget(b))

    def add_budget(self):
        cats = {c["name"]: c["id"] for c in self.db.get_categories(EXPENSE)}

        def submit(v):
            self.db.set_budget(cats[v["cat"]], self.app.month, parse_amount_msg(v["amount"]))
        r = FormDialog(self.app, f"{int(self.app.month[5:])}월 예산 추가",
                       [("cat", "카테고리", "option", None, list(cats)),
                        ("amount", "한 달 예산", "entry", "", "예) 300,000")], submit).show()
        if r:
            self.refresh()

    def edit_budget(self, b):
        def submit(v):
            self.db.set_budget(b["category_id"], self.app.month, parse_amount_msg(v["amount"]))
        r = FormDialog(self.app, f"{b['name']} 예산", [("amount", "한 달 예산", "entry",
                                                       f"{b['limit_amount']:,}", "")],
                       submit, on_delete=lambda: self.db.delete_budget(b["id"])).show()
        if r:
            self.refresh()

    def copy_prev(self):
        prev = shift_month(self.app.month, -1)
        n = self.db.copy_budgets(prev, self.app.month)
        self.app.toast(f"지난달 예산 {n}개를 가져왔어요" if n else "가져올 예산이 없어요")
        self.refresh()


def parse_amount_msg(text):
    try:
        return parse_amount(text)
    except ValueError:
        raise ValueError("금액을 숫자로 입력해 주세요.")


# ======================================================================
#  페이지: 고정 지출
# ======================================================================
class RecurringPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.db = app, app.db
        top = card(self)
        top.pack(fill="x")
        inner = ctk.CTkFrame(top, fg_color="transparent")
        inner.pack(fill="x", padx=28, pady=22)
        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(side="right", anchor="n")
        blue_button(btns, "+ 고정 항목 추가", self.add, width=130).pack(side="left", padx=4)
        gray_button(btns, "지금 자동 등록", self.run_now, width=120).pack(side="left")
        ctk.CTkLabel(inner, text="매달 나가는 돈", font=F(15), text_color=SUB2, anchor="w").pack(fill="x")
        self.big = ctk.CTkLabel(inner, font=F(32, True), text_color=TEXT, anchor="w")
        self.big.pack(fill="x")
        self.detail = ctk.CTkLabel(inner, font=F(13), text_color=SUB, anchor="w", justify="left")
        self.detail.pack(fill="x")
        self.list = ctk.CTkScrollableFrame(self, fg_color=CARD, corner_radius=18,
                                           scrollbar_button_color=GRAY_HOVER)
        self.list.pack(fill="both", expand=True, pady=(14, 0))

    def refresh(self):
        rows = self.db.get_recurring()
        exp = sum(r["amount"] for r in rows if r["type"] == EXPENSE)
        inc = sum(r["amount"] for r in rows if r["type"] == INCOME)
        self.big.configure(text=won(exp))
        self.detail.configure(text=f"고정 수입 {won(inc)}  ·  월세, 통신비, 구독료처럼 매달 반복되는 항목은 "
                                   "날짜가 되면 프로그램을 켤 때 자동으로 내역에 들어가요")
        clear(self.list)
        if not rows:
            tk.Label(self.list, text="등록된 고정 항목이 없어요", bg=CARD, fg=SUB, font=TF(15)).pack(pady=60)
        for r in rows:
            row = tk.Frame(self.list, bg=CARD)
            row.pack(fill="x", pady=2)
            day = tk.Label(row, text=f"매월\n{r['day']}일", bg=BLUE_LIGHT, fg=BLUE, font=TF(12, True),
                           width=5, pady=4)
            day.pack(side="left", padx=(16, 10), pady=10)
            avatar(row, r["category"], self.app.cat_color(r["category_id"]), CARD).pack(side="left", padx=(0, 12))
            mid = tk.Frame(row, bg=CARD)
            mid.pack(side="left", fill="x", expand=True)
            tk.Label(mid, text=r["memo"] or r["category"], bg=CARD, fg=TEXT, font=TF(15, True),
                     anchor="w").pack(fill="x")
            last = r["last_applied_month"] or "아직 없음"
            tk.Label(mid, text=f"{r['category']}  ·  {r['account']}  ·  마지막 등록 {last}", bg=CARD,
                     fg=SUB, font=TF(12), anchor="w").pack(fill="x")
            ctk.CTkButton(row, text="삭제", width=50, height=30, fg_color="transparent", hover_color="#FFF0F1",
                          text_color=SUB, font=F(12, True),
                          command=lambda rid=r["id"]: self.delete(rid)).pack(side="right", padx=(4, 12))
            tk.Label(row, text=won(r["amount"], r["type"]), bg=CARD,
                     fg=BLUE if r["type"] == INCOME else TEXT, font=TF(15, True)).pack(side="right", padx=8)

    def add(self):
        cats = {f"{c['name']} ({c['type']})": c for c in self.db.get_categories()}
        accs = {a["name"]: a["id"] for a in self.db.get_accounts()}

        def submit(v):
            try:
                day = int(v["day"])
                assert 1 <= day <= 31
            except (ValueError, AssertionError):
                raise ValueError("날짜는 1~31 사이 숫자로 입력해 주세요.")
            c = cats[v["cat"]]
            self.db.add_recurring(day, c["type"], parse_amount_msg(v["amount"]), c["id"], accs[v["acc"]], v["memo"])
        r = FormDialog(self.app, "고정 항목 추가", [
            ("memo", "이름", "entry", "", "예) 월세, 넷플릭스, 월급"),
            ("cat", "카테고리", "option", None, list(cats)),
            ("amount", "금액", "entry", "", "예) 13,500"),
            ("day", "매월 며칠?", "entry", "1", "1~31"),
            ("acc", "결제수단", "option", None, list(accs)),
        ], submit, ok_text="추가").show()
        if r:
            self.refresh()

    def delete(self, rid):
        if messagebox.askyesno("삭제", "이 고정 항목을 삭제할까요?\n(이미 들어간 내역은 그대로 남아요)"):
            self.db.delete_recurring(rid)
            self.refresh()

    def run_now(self):
        n = self.db.apply_recurring()
        self.app.toast(f"{n}건을 내역에 넣었어요" if n else "새로 넣을 항목이 없어요")
        self.refresh()


# ======================================================================
#  페이지: 설정
# ======================================================================
class SettingsPage(ctk.CTkScrollableFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent", scrollbar_button_color=GRAY_HOVER)
        self.app, self.db = app, app.db

        self.cat_card = card(self)
        self.cat_card.pack(fill="x")
        self.acc_card = card(self)
        self.acc_card.pack(fill="x", pady=14)

        data = card(self)
        data.pack(fill="x")
        title_label(data, "데이터").pack(fill="x", padx=24, pady=(20, 4))
        ctk.CTkLabel(data, text="CSV는 엑셀에서 열 수 있어요. 백업 파일로 언제든 되돌릴 수 있어요.",
                     font=F(13), text_color=SUB, anchor="w").pack(fill="x", padx=24)
        row = ctk.CTkFrame(data, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(12, 22))
        for text, cmd in (("CSV 내보내기 (전체)", app.export_all), ("CSV 가져오기", app.import_csv),
                          ("백업 저장", app.backup), ("백업에서 복원", app.restore),
                          ("샘플 데이터 넣기", app.insert_sample)):
            gray_button(row, text, cmd, height=40).pack(side="left", padx=(0, 8))

    def refresh(self):
        # 카테고리
        clear(self.cat_card)
        head = ctk.CTkFrame(self.cat_card, fg_color="transparent")
        head.pack(fill="x", padx=24, pady=(20, 6))
        title_label(head, "카테고리").pack(side="left")
        ctk.CTkLabel(head, text="눌러서 이름 변경/삭제", font=F(13), text_color=SUB).pack(side="left", padx=10)
        for type_ in (EXPENSE, INCOME):
            ctk.CTkLabel(self.cat_card, text=type_, font=F(13, True), text_color=SUB2,
                         anchor="w").pack(fill="x", padx=24, pady=(8, 4))
            grid = ctk.CTkFrame(self.cat_card, fg_color="transparent")
            grid.pack(fill="x", padx=24)
            cats = self.db.get_categories(type_)
            for i, c in enumerate(cats):
                ctk.CTkButton(grid, text=f"  {c['name']}", width=120, height=36, corner_radius=18,
                              fg_color=GRAY, hover_color=GRAY_HOVER, text_color=TEXT, font=F(13, True),
                              anchor="w", command=lambda c=c: self.edit_cat(c)).grid(
                    row=i // 7, column=i % 7, padx=(0, 6), pady=3)
            n = len(cats)
            ctk.CTkButton(grid, text="+ 추가", width=90, height=36, corner_radius=18, fg_color=BLUE_LIGHT,
                          hover_color="#D6E8FF", text_color=BLUE, font=F(13, True),
                          command=lambda t=type_: self.add_cat(t)).grid(row=n // 7, column=n % 7, pady=3)
        ctk.CTkFrame(self.cat_card, height=16, fg_color="transparent").pack()

        # 결제수단
        clear(self.acc_card)
        head = ctk.CTkFrame(self.acc_card, fg_color="transparent")
        head.pack(fill="x", padx=24, pady=(20, 6))
        title_label(head, "결제수단").pack(side="left")
        blue_button(head, "+ 추가", self.add_acc, width=80, height=32).pack(side="right")
        box = tk.Frame(self.acc_card, bg=CARD)
        box.pack(fill="x", padx=10, pady=(0, 14))
        for a in self.db.account_balances():
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x")
            av = avatar(row, a["name"], CAT_COLORS[a["id"] % len(CAT_COLORS)], CARD)
            av.pack(side="left", padx=(14, 12), pady=8)
            name = tk.Label(row, text=a["name"], bg=CARD, fg=TEXT, font=TF(15, True))
            name.pack(side="left")
            init = tk.Label(row, text=f"시작 잔액 {won(a['initial_balance'])}", bg=CARD, fg=SUB, font=TF(12))
            init.pack(side="left", padx=12)
            bal = tk.Label(row, text=won(a["balance"]), bg=CARD, fg=RED if a["balance"] < 0 else TEXT,
                           font=TF(15, True))
            bal.pack(side="right", padx=16)
            hoverable([row, av, name, init, bal], lambda a=a: self.edit_acc(a))

    def add_cat(self, type_):
        r = FormDialog(self.app, f"{type_} 카테고리 추가", [("name", "이름", "entry", "", "예) 반려동물")],
                       lambda v: self.db.add_category(_need(v["name"]), type_), ok_text="추가").show()
        if r:
            self.refresh()

    def edit_cat(self, c):
        r = FormDialog(self.app, "카테고리 수정", [("name", "이름", "entry", c["name"], "")],
                       lambda v: self.db.rename_category(c["id"], _need(v["name"])),
                       on_delete=lambda: self.db.delete_category(c["id"])).show()
        if r:
            self.refresh()

    def add_acc(self):
        r = FormDialog(self.app, "결제수단 추가", [("name", "이름", "entry", "", "예) 적금통장"),
                                              ("init", "시작 잔액", "entry", "0", "")],
                       lambda v: self.db.add_account(_need(v["name"]), _int_msg(v["init"])),
                       ok_text="추가").show()
        if r:
            self.refresh()

    def edit_acc(self, a):
        r = FormDialog(self.app, "결제수단 수정", [("name", "이름", "entry", a["name"], ""),
                                              ("init", "시작 잔액", "entry", f"{a['initial_balance']:,}", "")],
                       lambda v: self.db.update_account(a["id"], _need(v["name"]), _int_msg(v["init"])),
                       on_delete=lambda: self.db.delete_account(a["id"])).show()
        if r:
            self.refresh()


def _need(text):
    if not text.strip():
        raise ValueError("이름을 입력해 주세요.")
    return text


def _int_msg(text):
    try:
        return int(text.replace(",", "").replace("원", "").strip() or 0)
    except ValueError:
        raise ValueError("잔액은 숫자로 입력해 주세요.")


# ======================================================================
#  메인 창
# ======================================================================
NAV = [("홈", "⌂", HomePage), ("내역", "☰", TxPage), ("통계", "◔", StatsPage),
       ("예산", "◎", BudgetPage), ("고정 지출", "↻", RecurringPage), ("설정", "⚙", SettingsPage)]


class App(ctk.CTk):
    def __init__(self, db_path=DB_PATH):
        super().__init__(fg_color=BG)
        global S
        S = self.winfo_fpixels("1i") / 96
        self.title("가계부")
        self.geometry("1240x800")
        self.minsize(1100, 700)
        self.db = BudgetDB(db_path)
        self.month = date.today().strftime("%Y-%m")
        self.current = None

        self._build_sidebar()
        main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        main.pack(side="left", fill="both", expand=True)
        header = ctk.CTkFrame(main, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(26, 14))
        self.page_title = ctk.CTkLabel(header, font=F(26, True), text_color=TEXT)
        self.page_title.pack(side="left")
        self.month_box = ctk.CTkFrame(header, fg_color="transparent")
        self.month_box.pack(side="right")
        gray_button(self.month_box, "‹", lambda: self.change_month(-1), width=38, height=38,
                    font=F(20, True)).pack(side="left")
        self.month_label = ctk.CTkLabel(self.month_box, font=F(17, True), text_color=TEXT, width=130)
        self.month_label.pack(side="left")
        gray_button(self.month_box, "›", lambda: self.change_month(1), width=38, height=38,
                    font=F(20, True)).pack(side="left")
        gray_button(self.month_box, "이번 달", self.go_today, width=70, height=38).pack(side="left", padx=(8, 0))

        self.page_area = ctk.CTkFrame(main, fg_color="transparent")
        self.page_area.pack(fill="both", expand=True, padx=32, pady=(0, 26))
        self.pages = {name: cls(self.page_area, self) for name, _icon, cls in NAV}

        self._update_month_label()
        self.show("홈")

        self.bind("<Control-f>", lambda e: self.find())
        self.bind("<Control-n>", lambda e: self.add_tx())
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        added = self.db.apply_recurring()
        if added:
            self.after(600, lambda: (self.toast(f"고정 항목 {added}건이 자동으로 들어갔어요"), self.refresh()))

    def _build_sidebar(self):
        sb = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=CARD)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)
        logo = ctk.CTkFrame(sb, fg_color="transparent")
        logo.pack(fill="x", padx=22, pady=(30, 26))
        ctk.CTkLabel(logo, text="₩", width=36, height=36, corner_radius=10, fg_color=BLUE,
                     text_color="white", font=F(18, True)).pack(side="left")
        ctk.CTkLabel(logo, text="  가계부", font=F(21, True), text_color=TEXT).pack(side="left")
        self.nav_buttons = {}
        for name, icon, _cls in NAV:
            b = ctk.CTkButton(sb, text=f"  {icon}    {name}", anchor="w", height=46, corner_radius=12,
                              fg_color="transparent", hover_color=GRAY, text_color=SUB2,
                              font=F(15, True), command=lambda n=name: self.show(n))
            b.pack(fill="x", padx=14, pady=2)
            self.nav_buttons[name] = b
        blue_button(sb, "+  내역 추가", self.add_tx, height=52, font=F(16, True)).pack(
            side="bottom", fill="x", padx=18, pady=(0, 18))
        ctk.CTkLabel(sb, text="Ctrl+N 추가  ·  Ctrl+F 검색", font=F(12), text_color=SUB).pack(
            side="bottom", pady=(0, 8))

    # --- 화면 전환 --------------------------------------------------------
    def show(self, name):
        if self.current:
            self.pages[self.current].pack_forget()
        self.current = name
        self.pages[name].pack(fill="both", expand=True)
        for n, b in self.nav_buttons.items():
            on = n == name
            b.configure(fg_color=BLUE_LIGHT if on else "transparent", text_color=BLUE if on else SUB2,
                        hover_color=BLUE_LIGHT if on else GRAY)
        self.page_title.configure(text={"홈": "안녕하세요!"}.get(name, name))
        if name == "설정":
            self.month_box.pack_forget()
        else:
            self.month_box.pack(side="right")
        self.pages[name].refresh()

    def refresh(self):
        self.pages[self.current].refresh()

    def _update_month_label(self):
        y, m = self.month.split("-")
        self.month_label.configure(text=f"{y}년 {int(m)}월")

    def change_month(self, delta):
        self.month = shift_month(self.month, delta)
        self._update_month_label()
        self.refresh()

    def go_today(self):
        self.month = date.today().strftime("%Y-%m")
        self._update_month_label()
        self.refresh()

    def find(self):
        self.show("내역")
        self.pages["내역"].focus_search()

    def cat_color(self, cat_id):
        return CAT_COLORS[cat_id % len(CAT_COLORS)]

    # --- 알림 -------------------------------------------------------------
    def toast(self, text, color=TEXT):
        lbl = ctk.CTkLabel(self, text=f"   {text}   ", fg_color=color, text_color="white", corner_radius=14,
                           font=F(14, True), height=46)
        lbl.place(relx=0.59, rely=0.93, anchor="center")
        lbl.lift()
        self.after(2300, lambda: lbl.winfo_exists() and lbl.destroy())

    def check_budget(self, cat_id, month):
        for b in self.db.budget_status(month):
            if b["category_id"] == cat_id:
                rate = b["spent"] / b["limit_amount"]
                if rate > 1:
                    self.toast(f"{b['name']} 예산을 {won(b['spent'] - b['limit_amount'])} 넘었어요", RED)
                    return True
                if rate >= 0.8:
                    self.toast(f"{b['name']} 예산의 {rate:.0%}를 썼어요", ORANGE)
                    return True
        return False

    # --- 내역 추가/수정 ---------------------------------------------------
    def add_tx(self):
        self._open_tx(None)

    def edit_tx(self, tx_id):
        self._open_tx(self.db.get_transaction(tx_id))

    def _open_tx(self, tx):
        r = TransactionDialog(self, tx).show()
        if not r:
            return
        self.refresh()
        if r[0] == "deleted":
            self.toast("삭제했어요")
        elif not (r[1] == EXPENSE and self.check_budget(r[2], r[3])):
            self.toast("저장했어요")

    # --- 파일 -------------------------------------------------------------
    def export_all(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV 파일", "*.csv")],
                                            initialfile="가계부_전체.csv")
        if path:
            self.toast(f"{self.db.export_csv(path)}건을 내보냈어요")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV 파일", "*.csv")])
        if not path:
            return
        try:
            ok, errors = self.db.import_csv(path)
        except Exception as e:
            messagebox.showerror("가져오기 실패", str(e))
            return
        if errors:
            messagebox.showwarning("가져오기 결과", f"{ok}건 성공, {len(errors)}건 실패\n\n" + "\n".join(errors[:10]))
        else:
            self.toast(f"{ok}건을 가져왔어요")
        self.refresh()

    def backup(self):
        path = filedialog.asksaveasfilename(defaultextension=".db", filetypes=[("가계부 백업", "*.db")],
                                            initialfile=f"가계부_백업_{date.today():%Y%m%d}.db")
        if path:
            self.db.backup(path)
            self.toast("백업했어요")

    def restore(self):
        path = filedialog.askopenfilename(filetypes=[("가계부 백업", "*.db")])
        if not path or not messagebox.askyesno("복원", "지금 데이터가 백업 파일 내용으로 바뀌어요.\n계속할까요?"):
            return
        try:
            self.db.restore(path)
        except Exception as e:
            messagebox.showerror("복원 실패", f"가계부 백업 파일이 아니에요.\n{e}")
            return
        self.toast("복원했어요")
        self.refresh()

    def insert_sample(self):
        ans = messagebox.askyesnocancel(
            "샘플 데이터", "최근 12개월치 연습용 데이터(내역·예산·고정 항목)를 넣어요.\n\n"
                        "[예]  지금 내역을 모두 지우고 새로 넣기\n[아니오]  지금 내역은 두고 추가하기")
        if ans is None:
            return
        from sample_data import generate
        n = generate(self.db, reset=ans)
        self.toast(f"샘플 내역 {n}건을 넣었어요")
        self.refresh()

    def on_close(self):
        self.db.close()
        self.destroy()


def main():
    ctk.set_appearance_mode("light")
    App().mainloop()


if __name__ == "__main__":
    main()
