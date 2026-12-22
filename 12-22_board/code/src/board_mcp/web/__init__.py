"""웹 게시판 화면 (Flask). MCP 서버와 같은 service.py, 같은 DB를 쓴다.

실행: uv run board-web   → http://127.0.0.1:5000
"""

import os
import secrets
from functools import wraps

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from .. import service

PAGE_SIZE = 15


def _secret_key() -> str:
    """세션 쿠키 서명용 키. DB 옆에 한 번 만들어 두고 계속 쓴다."""
    path = service.db_path().parent / "secret_key"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=_secret_key(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
    )

    # ---------- 공통 ----------

    def csrf_token() -> str:
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def load_user():
        me = service.whoami(session.get("user_id"))
        g.user = me if me.get("logged_in") else None
        if g.user is None:
            session.pop("user_id", None)
        if request.method == "POST":
            sent = request.form.get("csrf", "")
            if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
                abort(400, "보안 토큰이 없거나 만료된 요청입니다. 페이지를 새로 고친 뒤 다시 시도하세요.")

    def uid():
        return session.get("user_id")

    def back(default="index"):
        """처리 뒤 돌아갈 곳: 글 화면에서 온 요청이면 그 글, 아니면 이전 페이지. 같은 사이트 주소만 쓴다."""
        post_id = (request.view_args or {}).get("post_id")
        if post_id:
            return redirect(url_for("view_post", post_id=post_id))
        ref = request.referrer or ""
        if ref.startswith(request.host_url):
            return redirect(ref)
        return redirect(url_for(default))

    def login_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if g.user is None:
                flash("로그인이 필요합니다.", "error")
                return redirect(url_for("login", next=request.path))
            return fn(*args, **kwargs)

        return wrapper

    def action(fn, ok_message=None, to=None):
        """service 함수를 실행하고, BoardError면 안내 문구를 띄운 뒤 원래 페이지로 돌아간다."""
        try:
            result = fn()
        except service.BoardError as e:
            flash(str(e), "error")
            return back()
        if ok_message:
            flash(ok_message, "ok")
        return redirect(to(result)) if to else back()

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("message.html", title="잘못된 요청", message=e.description), 400

    @app.errorhandler(404)
    def not_found(e):
        return render_template("message.html", title="없는 페이지", message="주소를 확인하세요."), 404

    # ---------- 읽기 ----------

    @app.get("/")
    def index():
        board = request.args.get("board") or None
        q = (request.args.get("q") or "").strip()
        page = request.args.get("page", 1, type=int)
        try:
            if q:
                data = service.search_posts(uid(), q, board, page, PAGE_SIZE)
            else:
                data = service.list_posts(uid(), board, page, PAGE_SIZE)
        except service.BoardError as e:
            flash(str(e), "error")
            return redirect(url_for("index"))
        return render_template("index.html", data=data, boards=service.list_boards(uid()), board=board, q=q)

    @app.get("/post/<int:post_id>")
    def view_post(post_id):
        seen = session.get("seen", [])
        try:
            post = service.get_post(uid(), post_id, count_view=post_id not in seen)
        except service.BoardError as e:
            return render_template("message.html", title="글을 찾을 수 없습니다", message=str(e)), 404
        if post_id not in seen:
            session["seen"] = (seen + [post_id])[-200:]
        return render_template("post.html", post=post)

    # ---------- 계정 ----------

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            try:
                user = service.authenticate(request.form.get("username", ""), request.form.get("password", ""))
            except service.BoardError as e:
                flash(str(e), "error")
                return render_template("login.html", mode="login", username=request.form.get("username", ""))
            session["user_id"] = user["id"]
            flash(f"{user['username']}님, 환영합니다.", "ok")
            nxt = request.form.get("next") or ""
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("index"))
        return render_template("login.html", mode="login", username="")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            if request.form.get("password") != request.form.get("password2"):
                flash("비밀번호 확인이 다릅니다.", "error")
                return render_template("login.html", mode="register", username=request.form.get("username", ""))
            try:
                user = service.register(request.form.get("username", ""), request.form.get("password", ""))
            except service.BoardError as e:
                flash(str(e), "error")
                return render_template("login.html", mode="register", username=request.form.get("username", ""))
            session["user_id"] = user["id"]
            extra = " 첫 가입자라 관리자가 되었습니다." if user["role"] == "admin" else ""
            flash(f"가입했습니다.{extra}", "ok")
            return redirect(url_for("index"))
        return render_template("login.html", mode="register", username="")

    @app.post("/logout")
    def logout():
        session.pop("user_id", None)
        flash("로그아웃했습니다.", "ok")
        return redirect(url_for("index"))

    # ---------- 글 ----------

    def writable_boards():
        boards = service.list_boards(uid())
        if g.user and g.user["role"] == "admin":
            return boards
        return [b for b in boards if b["write"] != "관리자만"]

    @app.route("/write", methods=["GET", "POST"])
    @login_required
    def write():
        if request.method == "POST":
            form = request.form
            try:
                post = service.create_post(uid(), form.get("title", ""), form.get("content", ""), form.get("board", "자유"))
            except service.BoardError as e:
                flash(str(e), "error")
                return render_template("write.html", boards=writable_boards(), form=form, post=None)
            flash("글을 올렸습니다.", "ok")
            return redirect(url_for("view_post", post_id=post["id"]))
        return render_template(
            "write.html", boards=writable_boards(), form={"board": request.args.get("board", "자유")}, post=None
        )

    @app.route("/post/<int:post_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit(post_id):
        try:
            post = service.get_post(uid(), post_id, count_view=False)
        except service.BoardError as e:
            return render_template("message.html", title="글을 찾을 수 없습니다", message=str(e)), 404
        if post["author"] != g.user["username"]:
            flash("글 수정은 작성자 본인만 할 수 있습니다.", "error")
            return redirect(url_for("view_post", post_id=post_id))
        if request.method == "POST":
            return action(
                lambda: service.update_post(uid(), post_id, request.form.get("title"), request.form.get("content")),
                "글을 고쳤습니다.",
                lambda r: url_for("view_post", post_id=post_id),
            )
        return render_template("write.html", boards=[], form=post, post=post)

    @app.post("/post/<int:post_id>/delete")
    @login_required
    def delete(post_id):
        return action(lambda: service.delete_post(uid(), post_id), "글을 삭제했습니다.", lambda r: url_for("index"))

    @app.post("/post/<int:post_id>/like")
    @login_required
    def like(post_id):
        return action(lambda: service.like_post(uid(), post_id))

    @app.post("/post/<int:post_id>/pin")
    @login_required
    def pin(post_id):
        pinned = request.form.get("pinned") == "1"
        return action(lambda: service.pin_post(uid(), post_id, pinned), "고정했습니다." if pinned else "고정을 풀었습니다.")

    @app.post("/post/<int:post_id>/comment")
    @login_required
    def comment(post_id):
        return action(lambda: service.add_comment(uid(), post_id, request.form.get("content", "")))

    @app.post("/comment/<int:comment_id>/delete")
    @login_required
    def delete_comment(comment_id):
        return action(lambda: service.delete_comment(uid(), comment_id), "댓글을 삭제했습니다.")

    @app.post("/report")
    @login_required
    def report():
        f = request.form
        return action(
            lambda: service.report(uid(), f.get("target_type", ""), f.get("target_id", 0, type=int), f.get("reason", "")),
            "신고했습니다. 관리자가 검토합니다.",
        )

    # ---------- 관리자 ----------

    def admin_required(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user["role"] != "admin":
                abort(404)
            return fn(*args, **kwargs)

        return wrapper

    @app.get("/admin")
    @admin_required
    def admin():
        status = request.args.get("status", "open")
        if status not in ("open", "hidden", "dismissed"):
            status = "open"
        return render_template(
            "admin.html", reports=service.list_reports(uid(), status), status=status, boards=service.list_boards(uid())
        )

    @app.post("/admin/resolve")
    @admin_required
    def admin_resolve():
        f = request.form
        return action(
            lambda: service.resolve_report(uid(), f.get("target_type", ""), f.get("target_id", 0, type=int), f.get("action", "")),
            "처리했습니다.",
        )

    @app.post("/admin/ban")
    @admin_required
    def admin_ban():
        banned = request.form.get("banned") == "1"
        name = request.form.get("username", "")
        return action(lambda: service.set_ban(uid(), name, banned), f"{name}: {'이용 정지' if banned else '정지 해제'}")

    @app.post("/admin/board")
    @admin_required
    def admin_board():
        f = request.form
        return action(
            lambda: service.create_board(uid(), f.get("name", ""), f.get("description", ""), f.get("admin_only") == "1"),
            "게시판을 만들었습니다.",
        )

    @app.post("/admin/restore")
    @admin_required
    def admin_restore():
        return action(
            lambda: service.restore_post(uid(), request.form.get("post_id", 0, type=int)),
            "글을 되살렸습니다.",
            lambda r: url_for("view_post", post_id=r["id"]),
        )

    return app


def main() -> None:
    host = os.environ.get("BOARD_WEB_HOST", "127.0.0.1")
    port = int(os.environ.get("BOARD_WEB_PORT", "5000"))
    print(f"웹 게시판: http://{host}:{port}  (데이터: {service.db_path()})")
    create_app().run(host=host, port=port, debug=False)
