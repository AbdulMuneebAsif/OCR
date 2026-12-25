"""Run with: uvicorn --factory app.main:from_env"""
import hashlib
import hmac
import os
import secrets
import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from starlette.middleware.sessions import SessionMiddleware

from app.db import Document, Firm, User, make_session
from app.export import to_csv, to_xlsx
from app.extract import FIELDS, flags

MAX_BYTES = 10 * 1024 * 1024
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 15 * 60
MAGIC = {".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff", ".pdf": b"%PDF"}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


def create_app(database_url: str, upload_dir, secret: str, secure_cookies: bool = True) -> FastAPI:
    uploads = Path(upload_dir)
    uploads.mkdir(parents=True, exist_ok=True)
    Session = make_session(database_url)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SessionMiddleware, secret_key=secret, https_only=secure_cookies, same_site="lax")
    app.state.Session = Session
    app.state.clock = time.monotonic
    # Per process and lost on restart; use a shared store if you run several.
    failures: dict[tuple[str, str], list[float]] = {}

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Cache-Control"] = "no-store"
        return response

    def db():
        with Session() as s:
            yield s

    def page(request: Request, name: str, status: int = 200, **context):
        csrf = request.session.setdefault("csrf", secrets.token_urlsafe(32))
        return templates.TemplateResponse(request, name, {"csrf": csrf, **context}, status_code=status)

    def check_csrf(request: Request, csrf: str = Form("")):
        expected = request.session.get("csrf", "")
        if not expected or not hmac.compare_digest(csrf.encode(), expected.encode()):
            raise HTTPException(403, "Invalid form token")

    def current_user(request: Request, s=Depends(db)) -> User:
        user = s.get(User, request.session.get("user_id") or 0)
        if user is None:
            raise HTTPException(303, headers={"Location": "/login"})
        return user

    def own_document(doc_id: int, user: User = Depends(current_user), s=Depends(db)) -> Document:
        doc = s.get(Document, doc_id)
        if doc is None or doc.firm_id != user.firm_id:
            raise HTTPException(404)
        return doc

    def sign_in(request: Request, user: User):
        request.session.clear()
        request.session["user_id"] = user.id
        return RedirectResponse("/", 303)

    def documents(s, user: User):
        return s.scalars(select(Document).where(Document.firm_id == user.firm_id).order_by(Document.id.desc())).all()

    @app.get("/login")
    def login_page(request: Request):
        return page(request, "login.html")

    @app.post("/login", dependencies=[Depends(check_csrf)])
    def login(request: Request, email: str = Form(""), password: str = Form(""), s=Depends(db)):
        email = email.strip().lower()
        key = (request.client.host if request.client else "", email)
        now = app.state.clock()
        recent = [t for t in failures.get(key, []) if now - t < LOCKOUT_SECONDS]
        if len(recent) >= MAX_FAILED_LOGINS:
            return page(request, "login.html", 429, error="Too many attempts. Try again in 15 minutes.")
        user = s.scalar(select(User).where(User.email == email))
        if user is None or not check_password(password, user.password_hash):
            failures[key] = [*recent, now]
            return page(request, "login.html", 401, error="Wrong email or password.")
        failures.pop(key, None)
        return sign_in(request, user)

    @app.post("/signup", dependencies=[Depends(check_csrf)])
    def signup(request: Request, firm: str = Form(""), email: str = Form(""), password: str = Form(""),
               s=Depends(db)):
        email = email.strip().lower()
        if not firm.strip() or "@" not in email or len(password) < 10:
            return page(request, "login.html", 400, error="Enter a firm, an email and 10+ password characters.")
        if s.scalar(select(User).where(User.email == email)):
            return page(request, "login.html", 400, error="That email is already registered.")
        user = User(firm=Firm(name=firm.strip()), email=email, password_hash=hash_password(password))
        s.add(user)
        s.commit()
        return sign_in(request, user)

    @app.post("/logout", dependencies=[Depends(check_csrf)])
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login", 303)

    @app.get("/")
    def index(request: Request, user: User = Depends(current_user), s=Depends(db)):
        return page(request, "index.html", documents=documents(s, user))

    @app.post("/upload", dependencies=[Depends(check_csrf)])
    def upload(request: Request, files: list[UploadFile] = File(...), user: User = Depends(current_user),
               s=Depends(db)):
        accepted = []
        for file in files:  # validate everything before saving anything
            name = Path(file.filename or "").name
            suffix = Path(name).suffix.lower()
            content = file.file.read(MAX_BYTES + 1)
            if suffix not in MAGIC or not content.startswith(MAGIC[suffix]) or len(content) > MAX_BYTES:
                return page(request, "index.html", 400, documents=documents(s, user),
                            error=f"{name}: use a PDF, JPG or PNG up to 10 MB.")
            accepted.append((name, suffix, content))
        for name, suffix, content in accepted:
            path = (uploads / f"{uuid.uuid4().hex}{suffix}").resolve()
            path.write_bytes(content)
            s.add(Document(firm_id=user.firm_id, filename=name, path=str(path)))
        s.commit()
        return RedirectResponse("/", 303)

    @app.get("/documents/{doc_id}")
    def review(request: Request, doc: Document = Depends(own_document)):
        return page(request, "review.html", doc=doc, values=doc.fields, names=FIELDS,
                    flagged=flags(doc.fields))

    @app.get("/documents/{doc_id}/file")
    def document_file(doc: Document = Depends(own_document)):
        return FileResponse(doc.path, filename=doc.filename, content_disposition_type="inline")

    @app.post("/documents/{doc_id}", dependencies=[Depends(check_csrf)])
    async def approve(request: Request, doc: Document = Depends(own_document), s=Depends(db)):
        if doc.status in ("queued", "processing"):
            raise HTTPException(409, "Still being read")
        form = await request.form()
        values = {name: str(form.get(name, "")).strip() for name in FIELDS}
        flagged = flags(values)
        if flagged and form.get("confirm") != "yes":
            return page(request, "review.html", doc=doc, values=values, names=FIELDS, flagged=flagged,
                        error="Check the highlighted fields, then tick confirm to approve.")
        saved = s.get(Document, doc.id)
        saved.fields, saved.status = values, "approved"
        s.commit()
        return RedirectResponse("/", 303)

    @app.post("/documents/{doc_id}/delete", dependencies=[Depends(check_csrf)])
    def delete(doc: Document = Depends(own_document), s=Depends(db)):
        Path(doc.path).unlink(missing_ok=True)
        s.delete(s.get(Document, doc.id))
        s.commit()
        return RedirectResponse("/", 303)

    def approved(s, user):
        return [d for d in reversed(documents(s, user)) if d.status == "approved"]

    def download(content, media_type: str, name: str) -> Response:
        return Response(content, media_type=media_type,
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/export.csv")
    def export_csv(user: User = Depends(current_user), s=Depends(db)):
        return download(to_csv(approved(s, user)), "text/csv", "approved.csv")

    @app.get("/export.xlsx")
    def export_xlsx(user: User = Depends(current_user), s=Depends(db)):
        return download(to_xlsx(approved(s, user)), XLSX, "approved.xlsx")

    return app


def from_env() -> FastAPI:
    return create_app(os.environ.get("DATABASE_URL", "sqlite:///app.db"),
                      os.environ.get("UPLOAD_DIR", "uploads"),
                      os.environ["SECRET_KEY"],
                      os.environ.get("INSECURE_COOKIES") != "1")
