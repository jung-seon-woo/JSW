"""가계부 관리 프로그램 (Tkinter GUI)

실행: python app.py
데이터는 같은 폴더의 budget.db 파일에 저장됩니다.
"""
import os
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from db import EXPENSE, INCOME, BudgetDB, parse_amount, validate_date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "budget.db")

COLORS = ["#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F", "#EDC948",
          "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC", "#86BCB6", "#D37295"]
INCOME_COLOR = "#2E7D32"
EXPENSE_COLOR = "#C62828"


def won(n):
    return f"{n:,}원"


def shift_month(month, delta):
    y, m = map(int, month.split("-"))
    m += delta
    while m < 1:
        y, m = y - 1, m + 12
    while m > 12:
        y, m = y + 1, m - 12
    return f"{y:04d}-{m:02d}"


def month_range(month):
    """'2026-02' -> ('2026-02-01', '2026-02-31') : 문자열 비교용이라 31일로 충분"""
    return f"{month}-01", f"{month}-31"


# ======================================================================
#  거래 입력/수정 창
# ======================================================================
class TransactionDialog(tk.Toplevel):
    def __init__(self, app, tx=None):
        super().__init__(app.root)
        self.app = app
        self.db = app.db
        self.tx = tx
        self.result = False
        self.title("내역 수정" if tx else "내역 추가")
        self.resizable(False, False)
        self.transient(app.root)
        self.grab_set()

        self.type_var = tk.StringVar(value=tx["type"] if tx else EXPENSE)
        self.date_var = tk.StringVar(value=tx["date"] if tx else date.today().isoformat())
        self.amount_var = tk.StringVar(value=f"{tx['amount']:,}" if tx else "")
        self.cat_var = tk.StringVar()
        self.acc_var = tk.StringVar()
        self.memo_var = tk.StringVar(value=tx["memo"] if tx else "")

        frm = ttk.Frame(self, padding=15)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="구분").grid(row=0, column=0, sticky="w", pady=4)
        tf = ttk.Frame(frm)
        tf.grid(row=0, column=1, sticky="w")
        for t in (EXPENSE, INCOME):
            ttk.Radiobutton(tf, text=t, value=t, variable=self.type_var,
                            command=self._load_categories).pack(side="left", padx=(0, 10))

        ttk.Label(frm, text="날짜").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.date_var, width=25).grid(row=1, column=1, sticky="w")
        ttk.Label(frm, text="예) 2026-12-16", foreground="gray").grid(row=1, column=2, sticky="w", padx=5)

        ttk.Label(frm, text="금액").grid(row=2, column=0, sticky="w", pady=4)
        amount_entry = ttk.Entry(frm, textvariable=self.amount_var, width=25)
        amount_entry.grid(row=2, column=1, sticky="w")

        ttk.Label(frm, text="카테고리").grid(row=3, column=0, sticky="w", pady=4)
        self.cat_combo = ttk.Combobox(frm, textvariable=self.cat_var, state="readonly", width=23)
        self.cat_combo.grid(row=3, column=1, sticky="w")

        ttk.Label(frm, text="결제수단").grid(row=4, column=0, sticky="w", pady=4)
        self.accounts = {a["name"]: a["id"] for a in self.db.get_accounts()}
        acc_combo = ttk.Combobox(frm, textvariable=self.acc_var, state="readonly", width=23,
                                 values=list(self.accounts))
        acc_combo.grid(row=4, column=1, sticky="w")

        ttk.Label(frm, text="메모").grid(row=5, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.memo_var, width=40).grid(row=5, column=1, columnspan=2, sticky="w")

        bf = ttk.Frame(frm)
        bf.grid(row=6, column=0, columnspan=3, pady=(12, 0))
        ttk.Button(bf, text="저장", command=self._save).pack(side="left", padx=5)
        ttk.Button(bf, text="취소", command=self.destroy).pack(side="left", padx=5)

        self._load_categories()
        if tx:
            self.cat_var.set(next(n for n, i in self.categories.items() if i == tx["category_id"]))
            self.acc_var.set(next(n for n, i in self.accounts.items() if i == tx["account_id"]))
        elif self.accounts:
            self.acc_var.set(next(iter(self.accounts)))

        self.bind("<Return>", lambda e: self._save())
        self.bind("<Escape>", lambda e: self.destroy())
        amount_entry.focus_set()

    def _load_categories(self):
        self.categories = {c["name"]: c["id"] for c in self.db.get_categories(self.type_var.get())}
        self.cat_combo["values"] = list(self.categories)
        if self.cat_var.get() not in self.categories:
            self.cat_var.set(next(iter(self.categories), ""))

    def _save(self):
        try:
            d = validate_date(self.date_var.get().strip())
        except ValueError:
            messagebox.showerror("입력 오류", "날짜를 YYYY-MM-DD 형식으로 입력하세요.", parent=self)
            return
        try:
            amount = parse_amount(self.amount_var.get())
        except ValueError:
            messagebox.showerror("입력 오류", "금액은 0보다 큰 숫자로 입력하세요.", parent=self)
            return
        if self.cat_var.get() not in self.categories or self.acc_var.get() not in self.accounts:
            messagebox.showerror("입력 오류", "카테고리와 결제수단을 선택하세요.", parent=self)
            return

        args = (d, self.type_var.get(), amount, self.categories[self.cat_var.get()],
                self.accounts[self.acc_var.get()], self.memo_var.get())
        if self.tx:
            self.db.update_transaction(self.tx["id"], *args)
        else:
            self.db.add_transaction(*args)
        self.result = True
        if self.type_var.get() == EXPENSE:
            self.app.check_budget_alert(self.categories[self.cat_var.get()], d[:7], parent=self)
        self.destroy()


# ======================================================================
#  메인 프로그램
# ======================================================================
class BudgetApp:
    def __init__(self, root):
        self.root = root
        self.db = BudgetDB(DB_PATH)
        root.title("가계부")
        root.geometry("1000x680")
        root.minsize(900, 600)

        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("Treeview", rowheight=24)
        style.configure("Big.TLabel", font=("맑은 고딕", 13, "bold"))

        self.month = tk.StringVar(value=date.today().strftime("%Y-%m"))

        self._build_menu()
        self._build_header()

        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._build_tx_tab()
        self._build_stats_tab()
        self._build_budget_tab()
        self._build_recurring_tab()
        self._build_settings_tab()
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh())

        added = self.db.apply_recurring()
        self.refresh_all()
        if added:
            messagebox.showinfo("고정 항목", f"고정 수입/지출 {added}건이 이번 달 내역에 자동 등록되었습니다.")

        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------ 공통 UI
    def _build_menu(self):
        menubar = tk.Menu(self.root)
        fm = tk.Menu(menubar, tearoff=False)
        fm.add_command(label="CSV로 내보내기 (현재 목록)", command=self.export_csv)
        fm.add_command(label="CSV 가져오기", command=self.import_csv)
        fm.add_separator()
        fm.add_command(label="백업 파일 저장", command=self.backup)
        fm.add_command(label="백업에서 복원", command=self.restore)
        fm.add_separator()
        fm.add_command(label="샘플 데이터 넣기", command=self.insert_sample)
        fm.add_separator()
        fm.add_command(label="종료", command=self.on_close)
        menubar.add_cascade(label="파일", menu=fm)
        self.root.config(menu=menubar)

    def _build_header(self):
        hdr = ttk.Frame(self.root, padding=(10, 8))
        hdr.pack(fill="x")
        ttk.Button(hdr, text="◀", width=3, command=lambda: self.change_month(-1)).pack(side="left")
        ttk.Label(hdr, textvariable=self.month, style="Big.TLabel", width=9,
                  anchor="center").pack(side="left", padx=5)
        ttk.Button(hdr, text="▶", width=3, command=lambda: self.change_month(1)).pack(side="left")
        ttk.Button(hdr, text="이번 달", command=self.go_today).pack(side="left", padx=8)

        self.sum_net = ttk.Label(hdr, style="Big.TLabel")
        self.sum_net.pack(side="right", padx=10)
        self.sum_exp = ttk.Label(hdr, style="Big.TLabel", foreground=EXPENSE_COLOR)
        self.sum_exp.pack(side="right", padx=10)
        self.sum_inc = ttk.Label(hdr, style="Big.TLabel", foreground=INCOME_COLOR)
        self.sum_inc.pack(side="right", padx=10)

    def change_month(self, delta):
        self.month.set(shift_month(self.month.get(), delta))
        self.refresh_all()

    def go_today(self):
        self.month.set(date.today().strftime("%Y-%m"))
        self.refresh_all()

    def refresh_header(self):
        s = self.db.month_summary(self.month.get())
        self.sum_inc.config(text=f"수입 {won(s['income'])}")
        self.sum_exp.config(text=f"지출 {won(s['expense'])}")
        self.sum_net.config(text=f"잔액 {won(s['net'])}",
                            foreground=INCOME_COLOR if s["net"] >= 0 else EXPENSE_COLOR)

    def refresh(self):
        """현재 보고 있는 탭만 새로 그립니다."""
        self.refresh_header()
        tab = self.nb.index(self.nb.select())
        [self.refresh_tx, self.refresh_stats, self.refresh_budget,
         self.refresh_recurring, self.refresh_settings][tab]()

    def refresh_all(self):
        self._reload_filter_options()
        self.refresh()

    @staticmethod
    def _make_tree(parent, columns, widths, anchors=None):
        frame = ttk.Frame(parent)
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for i, (col, w) in enumerate(zip(columns, widths)):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=(anchors[i] if anchors else "w"))
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return frame, tree

    # ------------------------------------------------------------ 1. 내역 탭
    PERIODS = ["선택 월", "지난달", "최근 3개월", "올해", "전체", "직접 지정"]

    def _build_tx_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  내역  ")

        self.f_query = tk.StringVar()
        self.f_period = tk.StringVar(value="선택 월")
        self.f_start = tk.StringVar()
        self.f_end = tk.StringVar()
        self.f_type = tk.StringVar(value="전체")
        self.f_acc = tk.StringVar(value="전체")
        self.f_min = tk.StringVar()
        self.f_max = tk.StringVar()
        self.f_group = tk.BooleanVar(value=True)
        self.sort_col, self.sort_desc = "날짜", True
        self._search_job = None

        # --- 1줄: 통합 검색창 -------------------------------------------
        row1 = ttk.Frame(tab)
        row1.pack(fill="x")
        ttk.Label(row1, text="🔍", font=("Segoe UI Emoji", 13)).pack(side="left")
        self.search_entry = ttk.Entry(row1, textvariable=self.f_query, font=("맑은 고딕", 12))
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(4, 6), ipady=3)
        ttk.Button(row1, text="✕ 필터 초기화", command=self.reset_filter).pack(side="left")
        self.f_query.trace_add("write", lambda *_: self._schedule_search())
        ttk.Label(tab, foreground="gray", text=(
            "메모·카테고리·결제수단·금액·날짜를 한 번에 검색합니다. 띄어쓰기로 여러 단어 → 모두 포함된 내역 "
            "(예: 커피 카카오  /  택시  /  12-25  /  50000)   ·   Ctrl+F 검색창, Esc 지우기")
        ).pack(anchor="w", pady=(2, 6))

        # --- 2줄: 기간 빠른 선택 ------------------------------------------
        style = ttk.Style()
        style.configure("Chip.Toolbutton", padding=(10, 3))
        row2 = ttk.Frame(tab)
        row2.pack(fill="x")
        ttk.Label(row2, text="기간", width=6).pack(side="left")
        for p in self.PERIODS:
            ttk.Radiobutton(row2, text=p, value=p, variable=self.f_period, style="Chip.Toolbutton",
                            command=self._on_period_change).pack(side="left", padx=1)
        self.custom_frame = ttk.Frame(row2)
        ttk.Entry(self.custom_frame, textvariable=self.f_start, width=11).pack(side="left", padx=(8, 2))
        ttk.Label(self.custom_frame, text="~").pack(side="left")
        ttk.Entry(self.custom_frame, textvariable=self.f_end, width=11).pack(side="left", padx=2)
        ttk.Button(self.custom_frame, text="적용", width=5, command=self.refresh_tx).pack(side="left")
        self.period_label = ttk.Label(row2, foreground="gray")
        self.period_label.pack(side="right")

        # --- 3줄: 구분 / 결제수단 / 금액 ------------------------------------
        row3 = ttk.Frame(tab)
        row3.pack(fill="x", pady=(4, 0))
        ttk.Label(row3, text="구분", width=6).pack(side="left")
        for t in ("전체", EXPENSE, INCOME):
            ttk.Radiobutton(row3, text=t, value=t, variable=self.f_type, style="Chip.Toolbutton",
                            command=self.refresh_tx).pack(side="left", padx=1)
        ttk.Label(row3, text="결제수단").pack(side="left", padx=(16, 4))
        self.f_acc_combo = ttk.Combobox(row3, textvariable=self.f_acc, state="readonly", width=10)
        self.f_acc_combo.pack(side="left")
        self.f_acc_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_tx())
        ttk.Label(row3, text="금액").pack(side="left", padx=(16, 4))
        for var in (self.f_min, self.f_max):
            e = ttk.Entry(row3, textvariable=var, width=10)
            e.pack(side="left")
            e.bind("<Return>", lambda ev: self.refresh_tx())
            e.bind("<FocusOut>", lambda ev: self.refresh_tx())
            if var is self.f_min:
                ttk.Label(row3, text="~").pack(side="left", padx=2)
        ttk.Label(row3, text="원").pack(side="left", padx=(2, 0))
        ttk.Checkbutton(row3, text="날짜별로 묶어 보기", variable=self.f_group,
                        command=self.refresh_tx).pack(side="right")

        # --- 본문: 왼쪽 카테고리 패널 + 오른쪽 내역 목록 ---------------------
        body = ttk.PanedWindow(tab, orient="horizontal")
        body.pack(fill="both", expand=True, pady=6)

        left = ttk.Frame(body)
        ttk.Label(left, text="카테고리 (클릭해서 거르기, Ctrl+클릭 여러 개)",
                  foreground="gray").pack(anchor="w")
        cframe = ttk.Frame(left)
        cframe.pack(fill="both", expand=True)
        self.cat_tree = ttk.Treeview(cframe, columns=("건수", "합계"), show="tree headings",
                                     selectmode="extended", height=10)
        self.cat_tree.heading("#0", text="카테고리")
        self.cat_tree.heading("건수", text="건수")
        self.cat_tree.heading("합계", text="합계")
        self.cat_tree.column("#0", width=110)
        self.cat_tree.column("건수", width=45, anchor="e")
        self.cat_tree.column("합계", width=95, anchor="e")
        csb = ttk.Scrollbar(cframe, orient="vertical", command=self.cat_tree.yview)
        self.cat_tree.configure(yscrollcommand=csb.set)
        self.cat_tree.pack(side="left", fill="both", expand=True)
        csb.pack(side="right", fill="y")
        self.cat_tree.tag_configure("income", foreground=INCOME_COLOR)
        self.cat_tree.tag_configure("expense", foreground=EXPENSE_COLOR)
        self.cat_tree.tag_configure("head", font=("맑은 고딕", 9, "bold"))
        self.cat_tree.bind("<<TreeviewSelect>>", lambda e: self._fill_tx_tree())
        ttk.Button(left, text="카테고리 선택 해제",
                   command=lambda: self.cat_tree.selection_set(())).pack(fill="x", pady=(4, 0))
        body.add(left, weight=1)

        right = ttk.Frame(body)
        self.TX_COLS = ("날짜", "구분", "카테고리", "금액", "결제수단", "메모")
        frame, self.tx_tree = self._make_tree(
            right, self.TX_COLS, (110, 50, 95, 100, 85, 300),
            ("w", "center", "center", "e", "center", "w"))
        frame.pack(fill="both", expand=True)
        self.tx_tree.tag_configure("income", foreground=INCOME_COLOR)
        self.tx_tree.tag_configure("expense", foreground=EXPENSE_COLOR)
        self.tx_tree.tag_configure("group", background="#EEF2F7", font=("맑은 고딕", 9, "bold"))
        for col in self.TX_COLS:
            self.tx_tree.heading(col, command=lambda c=col: self._sort_by(c))
        self.tx_tree.bind("<Double-1>", lambda e: self.edit_tx())
        self.tx_tree.bind("<Delete>", lambda e: self.delete_tx())
        body.add(right, weight=4)

        # --- 하단 ----------------------------------------------------------
        bf = ttk.Frame(tab)
        bf.pack(fill="x")
        ttk.Button(bf, text="+ 내역 추가", command=self.add_tx).pack(side="left")
        ttk.Button(bf, text="수정", command=self.edit_tx).pack(side="left", padx=5)
        ttk.Button(bf, text="삭제", command=self.delete_tx).pack(side="left")
        self.tx_count = ttk.Label(bf, font=("맑은 고딕", 10, "bold"))
        self.tx_count.pack(side="right")
        self.active_filters = ttk.Label(tab, foreground="#1565C0")
        self.active_filters.pack(anchor="w", pady=(4, 0))

        # 단축키
        self.root.bind("<Control-f>", lambda e: self._focus_search())
        self.root.bind("<Control-n>", lambda e: self.add_tx())
        self.search_entry.bind("<Escape>", lambda e: self.f_query.set(""))

    def _focus_search(self):
        self.nb.select(0)
        self.search_entry.focus_set()
        self.search_entry.select_range(0, "end")

    def _schedule_search(self):
        """타이핑할 때마다 바로 검색하되, 0.25초 동안 입력이 멈추면 실행 (렉 방지)"""
        if self._search_job:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(250, self.refresh_tx)

    def _on_period_change(self):
        if self.f_period.get() == "직접 지정":
            start, end = self._period_range()
            if not self.f_start.get():
                self.f_start.set(start or f"{self.month.get()}-01")
                self.f_end.set(end or date.today().isoformat())
            self.custom_frame.pack(side="left")
        else:
            self.custom_frame.pack_forget()
        self.refresh_tx()

    def _period_range(self):
        """선택한 기간 버튼을 (시작일, 종료일)로 바꿉니다. 전체는 (None, None)"""
        p = self.f_period.get()
        sel = self.month.get()
        if p == "선택 월":
            return month_range(sel)
        if p == "지난달":
            return month_range(shift_month(sel, -1))
        if p == "최근 3개월":
            return f"{shift_month(sel, -2)}-01", f"{sel}-31"
        if p == "올해":
            return f"{sel[:4]}-01-01", f"{sel[:4]}-12-31"
        if p == "직접 지정":
            return self.f_start.get().strip() or None, self.f_end.get().strip() or None
        return None, None

    def _reload_filter_options(self):
        self.f_acc_map = {a["name"]: a["id"] for a in self.db.get_accounts()}
        self.f_acc_combo["values"] = ["전체", *self.f_acc_map]
        if self.f_acc.get() not in self.f_acc_map:
            self.f_acc.set("전체")

    def reset_filter(self):
        self.f_period.set("선택 월")
        self.custom_frame.pack_forget()
        self.f_type.set("전체")
        self.f_acc.set("전체")
        for v in (self.f_min, self.f_max, self.f_start, self.f_end):
            v.set("")
        self.cat_tree.selection_set(())
        self.f_query.set("")   # trace가 검색을 다시 실행함
        self.refresh_tx()

    @staticmethod
    def _to_int(s):
        s = s.replace(",", "").replace("원", "").strip()
        return int(s) if s.isdigit() else None

    def _base_rows(self):
        """카테고리 선택을 제외한 모든 조건으로 검색 (카테고리 패널 합계용)"""
        start, end = self._period_range()
        return self.db.search_transactions(
            start=start, end=end,
            type_=None if self.f_type.get() == "전체" else self.f_type.get(),
            account_id=self.f_acc_map.get(self.f_acc.get()),
            min_amount=self._to_int(self.f_min.get()),
            max_amount=self._to_int(self.f_max.get()),
            query=self.f_query.get().strip() or None)

    def _selected_cat_ids(self):
        return {int(i[2:]) for i in self.cat_tree.selection() if i.startswith("c:")}

    def current_tx_rows(self):
        """화면에 보이는 내역 (CSV 내보내기에도 사용)"""
        rows = self._base_rows()
        cats = self._selected_cat_ids()
        if cats:
            rows = [r for r in rows if r["category_id"] in cats]
        return self._sorted(rows)

    def _sorted(self, rows):
        key = {
            "날짜": lambda r: (r["date"], r["id"]),
            "구분": lambda r: r["type"],
            "카테고리": lambda r: r["category"],
            "금액": lambda r: r["amount"],
            "결제수단": lambda r: r["account"],
            "메모": lambda r: r["memo"] or "",
        }[self.sort_col]
        return sorted(rows, key=key, reverse=self.sort_desc)

    def _sort_by(self, col):
        if self.sort_col == col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col, self.sort_desc = col, col in ("날짜", "금액")
        self._fill_tx_tree()

    def refresh_tx(self):
        """검색 조건이 바뀌었을 때: 카테고리 패널과 목록을 모두 새로 그림"""
        self._search_job = None
        start, end = self._period_range()
        self.period_label.config(text=f"{start or '처음'} ~ {end or '끝'}".replace("-31", "-말일"))
        rows = self._base_rows()

        # 카테고리 패널 (선택 상태는 유지)
        keep = set(self.cat_tree.selection())
        self.cat_tree.delete(*self.cat_tree.get_children())
        groups = {}
        for r in rows:
            g = groups.setdefault(r["type"], {})
            name_cnt_sum = g.setdefault(r["category_id"], [r["category"], 0, 0])
            name_cnt_sum[1] += 1
            name_cnt_sum[2] += r["amount"]
        for type_ in (EXPENSE, INCOME):
            if type_ not in groups:
                continue
            items = sorted(groups[type_].items(), key=lambda kv: -kv[1][2])
            total = sum(v[2] for _, v in items)
            head = self.cat_tree.insert("", "end", iid=f"h:{type_}", open=True, tags=("head",),
                                        text=type_, values=(sum(v[1] for _, v in items), f"{total:,}"))
            tag = "income" if type_ == INCOME else "expense"
            for cid, (name, cnt, s) in items:
                self.cat_tree.insert(head, "end", iid=f"c:{cid}", text=name, tags=(tag,),
                                     values=(cnt, f"{s:,}"))
        self.cat_tree.selection_set([i for i in keep if self.cat_tree.exists(i)])
        self._fill_tx_tree(rows)

    def _fill_tx_tree(self, rows=None):
        rows = self._base_rows() if rows is None else rows
        cats = self._selected_cat_ids()
        if cats:
            rows = [r for r in rows if r["category_id"] in cats]
        rows = self._sorted(rows)

        tree = self.tx_tree
        tree.delete(*tree.get_children())
        for col in self.TX_COLS:
            arrow = (" ▼" if self.sort_desc else " ▲") if col == self.sort_col else ""
            tree.heading(col, text=col + arrow)

        grouped = self.f_group.get() and self.sort_col == "날짜"
        weekdays = "월화수목금토일"
        inc = exp = 0
        parent = ""
        day_rows = {}
        if grouped:
            for r in rows:
                day_rows.setdefault(r["date"], []).append(r)
        for r in rows:
            if grouped and parent != f"d:{r['date']}":
                d = r["date"]
                lst = day_rows[d]
                d_inc = sum(x["amount"] for x in lst if x["type"] == INCOME)
                d_exp = sum(x["amount"] for x in lst if x["type"] == EXPENSE)
                wd = weekdays[date.fromisoformat(d).weekday()]
                summary = "  ".join(s for s in (f"+{d_inc:,}" if d_inc else "",
                                                f"-{d_exp:,}" if d_exp else "") if s)
                parent = f"d:{d}"
                tree.insert("", "end", iid=parent, open=True, tags=("group",),
                            values=(f"{d} ({wd})", "", f"{len(lst)}건", summary, "", ""))
            is_inc = r["type"] == INCOME
            inc += r["amount"] if is_inc else 0
            exp += 0 if is_inc else r["amount"]
            sign = "+" if is_inc else "-"
            tree.insert(parent if grouped else "", "end", iid=str(r["id"]),
                        tags=("income" if is_inc else "expense",),
                        values=("" if grouped else r["date"], r["type"], r["category"],
                                f"{sign}{r['amount']:,}", r["account"], r["memo"]))

        self.tx_count.config(text=f"{len(rows)}건   수입 {won(inc)}   지출 {won(exp)}   "
                                  f"차액 {won(inc - exp)}")
        if not rows:
            tree.insert("", "end", iid="empty", values=("", "", "", "", "", "  검색 결과가 없습니다."))

        # 적용 중인 필터 표시
        active = []
        if self.f_query.get().strip():
            active.append(f"검색어 '{self.f_query.get().strip()}'")
        if self.f_period.get() != "선택 월":
            active.append(f"기간 {self.f_period.get()}")
        if self.f_type.get() != "전체":
            active.append(self.f_type.get())
        if self.f_acc.get() != "전체":
            active.append(self.f_acc.get())
        if self.f_min.get() or self.f_max.get():
            active.append(f"금액 {self.f_min.get() or '0'}~{self.f_max.get() or '∞'}")
        if cats:
            active.append("카테고리 " + ", ".join(self.cat_tree.item(f"c:{c}", "text") for c in cats))
        self.active_filters.config(text=("적용 중: " + "  ·  ".join(active)) if active else "")

    def _selected_id(self, tree):
        sel = tree.selection()
        if not sel or not sel[0].isdigit():   # 날짜 묶음 줄, '결과 없음' 줄은 제외
            return None
        return int(sel[0])

    def add_tx(self):
        dlg = TransactionDialog(self)
        self.root.wait_window(dlg)
        if dlg.result:
            self.refresh()

    def edit_tx(self):
        tx_id = self._selected_id(self.tx_tree)
        if tx_id is None:
            messagebox.showinfo("알림", "수정할 내역을 선택하세요.")
            return
        dlg = TransactionDialog(self, self.db.get_transaction(tx_id))
        self.root.wait_window(dlg)
        if dlg.result:
            self.refresh()

    def delete_tx(self):
        tx_id = self._selected_id(self.tx_tree)
        if tx_id is None:
            messagebox.showinfo("알림", "삭제할 내역을 선택하세요.")
            return
        tx = self.db.get_transaction(tx_id)
        vals = self.tx_tree.item(str(tx_id), "values")
        if messagebox.askyesno("삭제 확인",
                               f"{tx['date']} {vals[2]} {vals[3]}원 {tx['memo']}\n이 내역을 삭제할까요?"):
            self.db.delete_transaction(tx_id)
            self.refresh()

    def check_budget_alert(self, category_id, month, parent=None):
        for b in self.db.budget_status(month):
            if b["category_id"] != category_id:
                continue
            rate = b["spent"] / b["limit_amount"]
            if rate > 1:
                messagebox.showwarning(
                    "예산 초과",
                    f"[{b['name']}] 예산을 {won(b['spent'] - b['limit_amount'])} 초과했습니다!\n"
                    f"(예산 {won(b['limit_amount'])} / 지출 {won(b['spent'])})", parent=parent)
            elif rate >= 0.8:
                messagebox.showinfo(
                    "예산 경고",
                    f"[{b['name']}] 예산의 {rate:.0%}를 사용했습니다.\n"
                    f"남은 예산: {won(b['limit_amount'] - b['spent'])}", parent=parent)

    # ------------------------------------------------------------ 2. 통계 탭
    def _build_stats_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  통계  ")
        tab.columnconfigure(0, weight=1)
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(1, weight=1)

        top = ttk.Frame(tab)
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.stat_type = tk.StringVar(value=EXPENSE)
        ttk.Label(top, text="카테고리별:").pack(side="left")
        for t in (EXPENSE, INCOME):
            ttk.Radiobutton(top, text=t, value=t, variable=self.stat_type,
                            command=self.refresh_stats).pack(side="left", padx=4)

        self.pie_canvas = tk.Canvas(tab, bg="white", highlightthickness=1, highlightbackground="#ddd")
        self.pie_canvas.grid(row=1, column=0, sticky="nsew", padx=(0, 4), pady=6)
        self.bar_canvas = tk.Canvas(tab, bg="white", highlightthickness=1, highlightbackground="#ddd")
        self.bar_canvas.grid(row=1, column=1, sticky="nsew", padx=(4, 0), pady=6)

        acc = ttk.LabelFrame(tab, text="결제수단별 잔액", padding=6)
        acc.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.acc_label = ttk.Label(acc, font=("맑은 고딕", 10))
        self.acc_label.pack(anchor="w")

        for c in (self.pie_canvas, self.bar_canvas):
            c.bind("<Configure>", lambda e: self.refresh_stats())

    def refresh_stats(self):
        self._draw_pie()
        self._draw_bars()
        parts = []
        total = 0
        for a in self.db.account_balances():
            parts.append(f"{a['name']}: {won(a['balance'])}")
            total += a["balance"]
        self.acc_label.config(text="   |   ".join(parts) + f"      ▶ 합계 {won(total)}")

    def _draw_pie(self):
        c = self.pie_canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        type_ = self.stat_type.get()
        c.create_text(w / 2, 18, text=f"{self.month.get()} 카테고리별 {type_}",
                      font=("맑은 고딕", 11, "bold"))
        data = self.db.category_totals(self.month.get(), type_)
        total = sum(r["total"] for r in data)
        if not total:
            c.create_text(w / 2, h / 2, text="데이터가 없습니다", fill="gray")
            return

        size = min(w * 0.5, h - 60)
        x0, y0 = 20, 40 + (h - 60 - size) / 2
        start = 90.0
        for i, r in enumerate(data):
            color = COLORS[i % len(COLORS)]
            extent = -360 * r["total"] / total
            if len(data) == 1:   # Tk는 360도 호를 그리지 못하므로 원으로 대체
                c.create_oval(x0, y0, x0 + size, y0 + size, fill=color, outline="white")
            else:
                c.create_arc(x0, y0, x0 + size, y0 + size, start=start, extent=extent,
                             fill=color, outline="white", width=2, style=tk.PIESLICE)
            start += extent

        # 범례
        lx, ly = x0 + size + 20, 45
        for i, r in enumerate(data):
            if ly > h - 20:
                c.create_text(lx, ly, text="…", anchor="w")
                break
            color = COLORS[i % len(COLORS)]
            c.create_rectangle(lx, ly - 6, lx + 12, ly + 6, fill=color, outline="")
            c.create_text(lx + 18, ly, anchor="w", font=("맑은 고딕", 9),
                          text=f"{r['name']}  {r['total'] / total:.1%}  ({r['total']:,})")
            ly += 22

    def _draw_bars(self):
        c = self.bar_canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        c.create_text(w / 2, 18, text="최근 6개월 수입/지출 추이", font=("맑은 고딕", 11, "bold"))
        data = self.db.monthly_trend(self.month.get(), 6)
        max_v = max([max(i, e) for _, i, e in data] + [1])

        left, right, top, bottom = 50, 15, 50, h - 40
        chart_h = bottom - top
        c.create_line(left, bottom, w - right, bottom, fill="#999")
        # 눈금선
        for k in range(1, 5):
            y = bottom - chart_h * k / 4
            c.create_line(left, y, w - right, y, fill="#eee")
            c.create_text(left - 5, y, anchor="e", font=("맑은 고딕", 8), fill="gray",
                          text=f"{max_v * k / 4 / 10000:,.0f}만")

        slot = (w - left - right) / len(data)
        bar_w = min(slot * 0.3, 28)
        for i, (mon, inc, exp) in enumerate(data):
            cx = left + slot * i + slot / 2
            for val, color, dx in ((inc, INCOME_COLOR, -bar_w), (exp, EXPENSE_COLOR, 0)):
                bh = chart_h * val / max_v
                c.create_rectangle(cx + dx, bottom - bh, cx + dx + bar_w, bottom,
                                   fill=color, outline="")
            c.create_text(cx, bottom + 12, text=mon[2:].replace("-", "."), font=("맑은 고딕", 9))
        # 범례
        c.create_rectangle(w - 130, 35, w - 120, 45, fill=INCOME_COLOR, outline="")
        c.create_text(w - 115, 40, text="수입", anchor="w", font=("맑은 고딕", 9))
        c.create_rectangle(w - 75, 35, w - 65, 45, fill=EXPENSE_COLOR, outline="")
        c.create_text(w - 60, 40, text="지출", anchor="w", font=("맑은 고딕", 9))

    # ------------------------------------------------------------ 3. 예산 탭
    def _build_budget_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  예산  ")

        form = ttk.LabelFrame(tab, text="이번 달 예산 설정", padding=6)
        form.pack(fill="x")
        self.b_cat = tk.StringVar()
        self.b_amt = tk.StringVar()
        ttk.Label(form, text="지출 카테고리").pack(side="left")
        self.b_cat_combo = ttk.Combobox(form, textvariable=self.b_cat, state="readonly", width=14)
        self.b_cat_combo.pack(side="left", padx=5)
        ttk.Label(form, text="예산 금액").pack(side="left")
        ttk.Entry(form, textvariable=self.b_amt, width=14).pack(side="left", padx=5)
        ttk.Button(form, text="설정/변경", command=self.set_budget).pack(side="left", padx=5)
        ttk.Button(form, text="선택 삭제", command=self.delete_budget).pack(side="left")
        ttk.Button(form, text="지난달 예산 복사", command=self.copy_budget).pack(side="right")

        cols = ("카테고리", "예산", "지출", "남은 금액", "사용률", "진행")
        frame, self.b_tree = self._make_tree(
            tab, cols, (120, 110, 110, 110, 70, 300),
            ("center", "e", "e", "e", "center", "w"))
        frame.pack(fill="both", expand=True, pady=6)
        self.b_tree.tag_configure("over", foreground=EXPENSE_COLOR)
        self.b_tree.tag_configure("warn", foreground="#E65100")
        self.b_tree.tag_configure("ok", foreground=INCOME_COLOR)
        self.b_tree.bind("<<TreeviewSelect>>", self._on_budget_select)
        self.b_total = ttk.Label(tab, font=("맑은 고딕", 10, "bold"))
        self.b_total.pack(anchor="e")

    def refresh_budget(self):
        self.b_cats = {c["name"]: c["id"] for c in self.db.get_categories(EXPENSE)}
        self.b_cat_combo["values"] = list(self.b_cats)
        self.b_tree.delete(*self.b_tree.get_children())
        tot_limit = tot_spent = 0
        for b in self.db.budget_status(self.month.get()):
            rate = b["spent"] / b["limit_amount"]
            tag = "over" if rate > 1 else "warn" if rate >= 0.8 else "ok"
            filled = min(int(rate * 20), 20)
            bar = "█" * filled + "░" * (20 - filled) + (" 초과!" if rate > 1 else "")
            self.b_tree.insert("", "end", iid=str(b["id"]), tags=(tag,), values=(
                b["name"], f"{b['limit_amount']:,}", f"{b['spent']:,}",
                f"{b['limit_amount'] - b['spent']:,}", f"{rate:.0%}", bar))
            tot_limit += b["limit_amount"]
            tot_spent += b["spent"]
        if tot_limit:
            self.b_total.config(text=f"총 예산 {won(tot_limit)}  |  사용 {won(tot_spent)}"
                                     f"  |  남음 {won(tot_limit - tot_spent)}")
        else:
            self.b_total.config(text="설정된 예산이 없습니다. 위에서 카테고리별 예산을 추가하세요.")

    def _on_budget_select(self, _):
        sel = self.b_tree.selection()
        if sel:
            vals = self.b_tree.item(sel[0], "values")
            self.b_cat.set(vals[0])
            self.b_amt.set(vals[1])

    def set_budget(self):
        if self.b_cat.get() not in self.b_cats:
            messagebox.showerror("입력 오류", "카테고리를 선택하세요.")
            return
        try:
            amt = parse_amount(self.b_amt.get())
        except ValueError:
            messagebox.showerror("입력 오류", "예산 금액을 숫자로 입력하세요.")
            return
        self.db.set_budget(self.b_cats[self.b_cat.get()], self.month.get(), amt)
        self.b_amt.set("")
        self.refresh_budget()

    def delete_budget(self):
        bid = self._selected_id(self.b_tree)
        if bid and messagebox.askyesno("삭제 확인", "선택한 예산을 삭제할까요?"):
            self.db.delete_budget(bid)
            self.refresh_budget()

    def copy_budget(self):
        prev = shift_month(self.month.get(), -1)
        n = self.db.copy_budgets(prev, self.month.get())
        messagebox.showinfo("예산 복사", f"{prev} 예산 중 {n}건을 복사했습니다.")
        self.refresh_budget()

    # ------------------------------------------------------------ 4. 고정 항목 탭
    def _build_recurring_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  고정 수입/지출  ")

        ttk.Label(tab, foreground="gray", text=(
            "매달 같은 날 반복되는 항목(월세, 통신비, 구독료, 월급 등)을 등록하면 "
            "프로그램을 실행할 때 해당 날짜가 지났으면 자동으로 내역에 추가됩니다.")).pack(anchor="w")

        form = ttk.LabelFrame(tab, text="새 고정 항목", padding=6)
        form.pack(fill="x", pady=6)
        self.r_type = tk.StringVar(value=EXPENSE)
        self.r_day = tk.StringVar(value="1")
        self.r_amt = tk.StringVar()
        self.r_cat = tk.StringVar()
        self.r_acc = tk.StringVar()
        self.r_memo = tk.StringVar()

        for col, t in enumerate((EXPENSE, INCOME)):
            ttk.Radiobutton(form, text=t, value=t, variable=self.r_type,
                            command=self._reload_r_cats).grid(row=0, column=col)
        ttk.Label(form, text="매월").grid(row=0, column=2, padx=(10, 2))
        ttk.Spinbox(form, from_=1, to=31, textvariable=self.r_day, width=4).grid(row=0, column=3)
        ttk.Label(form, text="일").grid(row=0, column=4, padx=(2, 10))
        ttk.Label(form, text="금액").grid(row=0, column=5)
        ttk.Entry(form, textvariable=self.r_amt, width=10).grid(row=0, column=6, padx=4)
        ttk.Label(form, text="카테고리").grid(row=0, column=7)
        self.r_cat_combo = ttk.Combobox(form, textvariable=self.r_cat, state="readonly", width=10)
        self.r_cat_combo.grid(row=0, column=8, padx=4)
        ttk.Label(form, text="결제수단").grid(row=0, column=9)
        self.r_acc_combo = ttk.Combobox(form, textvariable=self.r_acc, state="readonly", width=9)
        self.r_acc_combo.grid(row=0, column=10, padx=4)
        ttk.Label(form, text="메모").grid(row=0, column=11)
        ttk.Entry(form, textvariable=self.r_memo, width=12).grid(row=0, column=12, padx=4)
        ttk.Button(form, text="추가", command=self.add_recurring).grid(row=0, column=13, padx=4)

        cols = ("매월", "구분", "카테고리", "금액", "결제수단", "메모", "마지막 등록")
        frame, self.r_tree = self._make_tree(
            tab, cols, (60, 60, 100, 100, 100, 250, 100),
            ("center", "center", "center", "e", "center", "w", "center"))
        frame.pack(fill="both", expand=True)
        bf = ttk.Frame(tab)
        bf.pack(fill="x", pady=(6, 0))
        ttk.Button(bf, text="선택 삭제", command=self.delete_recurring).pack(side="left")
        ttk.Button(bf, text="지금 자동 등록 실행", command=self.run_recurring).pack(side="left", padx=5)

    def _reload_r_cats(self):
        self.r_cats = {c["name"]: c["id"] for c in self.db.get_categories(self.r_type.get())}
        self.r_cat_combo["values"] = list(self.r_cats)
        if self.r_cat.get() not in self.r_cats:
            self.r_cat.set(next(iter(self.r_cats), ""))

    def refresh_recurring(self):
        self._reload_r_cats()
        self.r_accs = {a["name"]: a["id"] for a in self.db.get_accounts()}
        self.r_acc_combo["values"] = list(self.r_accs)
        if self.r_acc.get() not in self.r_accs:
            self.r_acc.set(next(iter(self.r_accs), ""))
        self.r_tree.delete(*self.r_tree.get_children())
        for r in self.db.get_recurring():
            self.r_tree.insert("", "end", iid=str(r["id"]), values=(
                f"{r['day']}일", r["type"], r["category"], f"{r['amount']:,}",
                r["account"], r["memo"], r["last_applied_month"] or "-"))

    def add_recurring(self):
        try:
            day = int(self.r_day.get())
            if not 1 <= day <= 31:
                raise ValueError
            amt = parse_amount(self.r_amt.get())
        except ValueError:
            messagebox.showerror("입력 오류", "날짜(1~31)와 금액을 올바르게 입력하세요.")
            return
        if self.r_cat.get() not in self.r_cats or self.r_acc.get() not in self.r_accs:
            messagebox.showerror("입력 오류", "카테고리와 결제수단을 선택하세요.")
            return
        self.db.add_recurring(day, self.r_type.get(), amt, self.r_cats[self.r_cat.get()],
                              self.r_accs[self.r_acc.get()], self.r_memo.get())
        self.r_amt.set("")
        self.r_memo.set("")
        self.refresh_recurring()

    def delete_recurring(self):
        rid = self._selected_id(self.r_tree)
        if rid and messagebox.askyesno("삭제 확인",
                                       "선택한 고정 항목을 삭제할까요?\n(이미 등록된 내역은 그대로 남습니다)"):
            self.db.delete_recurring(rid)
            self.refresh_recurring()

    def run_recurring(self):
        n = self.db.apply_recurring()
        messagebox.showinfo("자동 등록", f"{n}건이 등록되었습니다." if n else "새로 등록할 항목이 없습니다.")
        self.refresh()

    # ------------------------------------------------------------ 5. 설정 탭 (카테고리/결제수단)
    def _build_settings_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text="  카테고리 / 결제수단  ")
        tab.columnconfigure(0, weight=1)
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        # 카테고리
        cf = ttk.LabelFrame(tab, text="카테고리", padding=6)
        cf.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        frame, self.c_tree = self._make_tree(cf, ("구분", "이름"), (80, 200), ("center", "w"))
        frame.pack(fill="both", expand=True)
        self.c_tree.bind("<<TreeviewSelect>>", self._on_cat_select)
        cform = ttk.Frame(cf)
        cform.pack(fill="x", pady=(6, 0))
        self.c_type = tk.StringVar(value=EXPENSE)
        self.c_name = tk.StringVar()
        ttk.Combobox(cform, textvariable=self.c_type, state="readonly", width=5,
                     values=[EXPENSE, INCOME]).pack(side="left")
        ttk.Entry(cform, textvariable=self.c_name, width=14).pack(side="left", padx=4)
        ttk.Button(cform, text="추가", command=self.add_category).pack(side="left")
        ttk.Button(cform, text="이름 변경", command=self.rename_category).pack(side="left", padx=4)
        ttk.Button(cform, text="삭제", command=self.delete_category).pack(side="left")

        # 결제수단
        af = ttk.LabelFrame(tab, text="결제수단 (계좌/카드/현금)", padding=6)
        af.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        frame, self.a_tree = self._make_tree(af, ("이름", "초기 잔액", "현재 잔액"),
                                             (120, 110, 110), ("w", "e", "e"))
        frame.pack(fill="both", expand=True)
        self.a_tree.bind("<<TreeviewSelect>>", self._on_acc_select)
        aform = ttk.Frame(af)
        aform.pack(fill="x", pady=(6, 0))
        self.a_name = tk.StringVar()
        self.a_init = tk.StringVar(value="0")
        ttk.Label(aform, text="이름").pack(side="left")
        ttk.Entry(aform, textvariable=self.a_name, width=10).pack(side="left", padx=4)
        ttk.Label(aform, text="초기잔액").pack(side="left")
        ttk.Entry(aform, textvariable=self.a_init, width=10).pack(side="left", padx=4)
        ttk.Button(aform, text="추가", command=self.add_account).pack(side="left")
        ttk.Button(aform, text="수정", command=self.update_account).pack(side="left", padx=4)
        ttk.Button(aform, text="삭제", command=self.delete_account).pack(side="left")

    def refresh_settings(self):
        self.c_tree.delete(*self.c_tree.get_children())
        for c in self.db.get_categories():
            self.c_tree.insert("", "end", iid=str(c["id"]), values=(c["type"], c["name"]))
        self.a_tree.delete(*self.a_tree.get_children())
        for a in self.db.account_balances():
            self.a_tree.insert("", "end", iid=str(a["id"]), values=(
                a["name"], f"{a['initial_balance']:,}", f"{a['balance']:,}"))

    def _on_cat_select(self, _):
        sel = self.c_tree.selection()
        if sel:
            t, n = self.c_tree.item(sel[0], "values")
            self.c_type.set(t)
            self.c_name.set(n)

    def _on_acc_select(self, _):
        sel = self.a_tree.selection()
        if sel:
            n, init, _bal = self.a_tree.item(sel[0], "values")
            self.a_name.set(n)
            self.a_init.set(init)

    def _settings_action(self, func, *args):
        """DB 작업 실행 후 오류는 메시지로 보여주고, 성공하면 화면 갱신"""
        try:
            func(*args)
        except Exception as e:  # sqlite 중복 오류, 사용 중 삭제 오류 등
            msg = "이미 같은 이름이 있습니다." if "UNIQUE" in str(e) else str(e)
            messagebox.showerror("오류", msg)
            return
        self._reload_filter_options()
        self.refresh_settings()

    def add_category(self):
        if self.c_name.get().strip():
            self._settings_action(self.db.add_category, self.c_name.get(), self.c_type.get())

    def rename_category(self):
        cid = self._selected_id(self.c_tree)
        if cid and self.c_name.get().strip():
            self._settings_action(self.db.rename_category, cid, self.c_name.get())

    def delete_category(self):
        cid = self._selected_id(self.c_tree)
        if cid and messagebox.askyesno("삭제 확인", "선택한 카테고리를 삭제할까요?"):
            self._settings_action(self.db.delete_category, cid)

    def _parse_init(self):
        try:
            return int(self.a_init.get().replace(",", "").strip() or 0)
        except ValueError:
            messagebox.showerror("입력 오류", "초기 잔액은 숫자로 입력하세요.")
            return None

    def add_account(self):
        init = self._parse_init()
        if init is not None and self.a_name.get().strip():
            self._settings_action(self.db.add_account, self.a_name.get(), init)

    def update_account(self):
        aid = self._selected_id(self.a_tree)
        init = self._parse_init()
        if aid and init is not None and self.a_name.get().strip():
            self._settings_action(self.db.update_account, aid, self.a_name.get(), init)

    def delete_account(self):
        aid = self._selected_id(self.a_tree)
        if aid and messagebox.askyesno("삭제 확인", "선택한 결제수단을 삭제할까요?"):
            self._settings_action(self.db.delete_account, aid)

    # ------------------------------------------------------------ 파일 메뉴
    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV 파일", "*.csv")],
            initialfile=f"가계부_{self.month.get()}.csv")
        if path:
            n = self.db.export_csv(path, self.current_tx_rows())
            messagebox.showinfo("내보내기 완료", f"{n}건을 저장했습니다.\n{path}")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV 파일", "*.csv")])
        if not path:
            return
        try:
            ok, errors = self.db.import_csv(path)
        except Exception as e:
            messagebox.showerror("가져오기 실패", str(e))
            return
        msg = f"{ok}건을 가져왔습니다."
        if errors:
            msg += f"\n\n실패 {len(errors)}건:\n" + "\n".join(errors[:10])
        messagebox.showinfo("가져오기 결과", msg)
        self.refresh_all()

    def backup(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".db", filetypes=[("가계부 백업", "*.db")],
            initialfile=f"가계부_백업_{date.today():%Y%m%d}.db")
        if path:
            self.db.backup(path)
            messagebox.showinfo("백업 완료", f"백업 파일을 저장했습니다.\n{path}")

    def restore(self):
        path = filedialog.askopenfilename(filetypes=[("가계부 백업", "*.db")])
        if not path:
            return
        if not messagebox.askyesno("복원 확인", "현재 데이터가 백업 파일 내용으로 바뀝니다.\n계속할까요?"):
            return
        try:
            self.db.restore(path)
        except Exception as e:
            messagebox.showerror("복원 실패", f"올바른 가계부 백업 파일이 아닙니다.\n{e}")
            return
        messagebox.showinfo("복원 완료", "백업에서 복원했습니다.")
        self.refresh_all()

    def insert_sample(self):
        ans = messagebox.askyesnocancel(
            "샘플 데이터",
            "최근 12개월치 연습용 샘플 데이터(내역·예산·고정항목)를 넣습니다.\n\n"
            "[예]  기존 내역을 모두 지우고 새로 넣기\n"
            "[아니오]  기존 내역은 두고 추가하기")
        if ans is None:
            return
        from sample_data import generate
        n = generate(self.db, reset=ans)
        messagebox.showinfo("샘플 데이터", f"샘플 내역 {n}건을 추가했습니다.")
        self.refresh_all()

    def on_close(self):
        self.db.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    BudgetApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
