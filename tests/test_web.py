import os
import re
import time

import pytest
from fastapi.testclient import TestClient

from sqlalchemy import create_engine

from app.db import Base, Document
from app.main import LOCKOUT_SECONDS, MAX_BYTES, create_app
from app.worker import process_next

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class FakeExtractor:
    def extract(self, path):
        return {"vendor": "Acme", "date": "2026-01-02", "total": "10.00"}


@pytest.fixture
def app(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL")  # a throwaway database: it is wiped
    if url:
        engine = create_engine(url)
        Base.metadata.drop_all(engine)
        engine.dispose()
    return create_app(url or f"sqlite:///{tmp_path}/t.db", tmp_path / "uploads", "test-secret",
                      secure_cookies=False)


def token(client, url="/"):
    return re.search(r'name="csrf" value="([^"]+)"', client.get(url).text).group(1)


def signed_in(app, email):
    client = TestClient(app)
    client.post("/signup", data={"csrf": token(client, "/login"), "firm": "F", "email": email,
                                 "password": "long-password"})
    return client


def upload(client, name="a.png", content=PNG):
    return client.post("/upload", data={"csrf": token(client)}, files=[("files", (name, content))])


def test_upload_review_approve_export(app):
    client = signed_in(app, "a@example.com")
    assert "a.png" in upload(client).text
    process_next(app.state.Session, FakeExtractor())
    assert 'value="Acme"' in client.get("/documents/1").text
    assert "Acme" not in client.get("/export.csv").text  # not approved yet
    client.post("/documents/1", data={"csrf": token(client), "vendor": "Acme Ltd",
                                      "date": "2026-01-02", "total": "10.00"})
    assert "Acme Ltd" in client.get("/export.csv").text
    assert client.get("/export.xlsx").content[:2] == b"PK"


def test_flagged_values_need_confirmation(app):
    client = signed_in(app, "a@example.com")
    upload(client)
    process_next(app.state.Session, FakeExtractor())
    data = {"csrf": token(client), "vendor": "", "date": "2026-01-02", "total": "10.00"}
    assert "confirm" in client.post("/documents/1", data=data).text
    assert "<td>approved</td>" not in client.get("/").text
    client.post("/documents/1", data=data | {"confirm": "yes"})
    assert "<td>approved</td>" in client.get("/").text


def test_other_firm_gets_404(app):
    upload(signed_in(app, "a@example.com"))
    other = signed_in(app, "b@example.com")
    assert other.get("/documents/1").status_code == 404
    assert other.get("/documents/1/file").status_code == 404
    assert other.post("/documents/1/delete", data={"csrf": token(other)}).status_code == 404
    assert "a.png" not in other.get("/").text


def test_csrf_required(app):
    client = signed_in(app, "a@example.com")
    assert client.post("/upload", data={"csrf": "wrong"}, files=[("files", ("a.png", PNG))]).status_code == 403


@pytest.mark.parametrize("name,content", [("a.exe", PNG), ("a.png", b"not an image"),
                                          ("a.png", PNG + b"0" * MAX_BYTES)])
def test_bad_uploads_rejected(app, name, content):
    client = signed_in(app, "a@example.com")
    assert upload(client, name, content).status_code == 400


def test_delete_removes_record_and_file(app, tmp_path):
    client = signed_in(app, "a@example.com")
    upload(client)
    client.post("/documents/1/delete", data={"csrf": token(client)})
    assert not list((tmp_path / "uploads").iterdir())
    with app.state.Session() as s:
        assert s.query(Document).count() == 0


def test_login_and_logout(app):
    client = signed_in(app, "a@example.com")
    client.post("/logout", data={"csrf": token(client)})
    assert client.get("/export.csv", follow_redirects=False).status_code == 303
    bad = client.post("/login", data={"csrf": token(client, "/login"), "email": "a@example.com",
                                      "password": "nope"})
    assert bad.status_code == 401
    client.post("/login", data={"csrf": token(client, "/login"), "email": "a@example.com",
                                "password": "long-password"})
    assert "Upload" in client.get("/").text


def test_repeated_wrong_passwords_are_blocked(app):
    signed_in(app, "a@example.com")
    client = TestClient(app)

    def attempt(password):
        data = {"csrf": token(client, "/login"), "email": "a@example.com", "password": password}
        return client.post("/login", data=data, follow_redirects=False).status_code

    assert [attempt("nope") for _ in range(5)] == [401] * 5
    assert attempt("long-password") == 429
    app.state.clock = lambda: time.monotonic() + LOCKOUT_SECONDS + 1
    assert attempt("long-password") == 303
