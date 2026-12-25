# Document-to-data v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** Sign in, upload invoices, review extracted fields, export approved rows.

**Architecture:** FastAPI app with server-rendered pages and a separate worker process.
Extraction sits behind `Extractor`; Tesseract is the baseline until a cloud service is chosen.

**Tech Stack:** FastAPI, Jinja2, SQLAlchemy (PostgreSQL via `DATABASE_URL`, SQLite for development), pytesseract, pypdfium2, openpyxl, pytest.

**Spec:** docs/superpowers/specs/2026-12-25-document-to-data-design.md

## Global Constraints
- Fields: vendor, date, invoice_number, currency, subtotal, tax, total.
- Uploads: PDF, JPG, PNG; at most 10 MB and 10 PDF pages.
- Every document query is limited to the signed-in firm; other firms get 404.
- Never commit real documents. Legacy `pythonFiles/` stays untouched.

## Review Focus
1. Blank or non-invoice image: all required fields flagged, nothing invented.
2. Comma decimals ("1.234,56") parse to 1234.56.
3. Corrupt file marks the document failed and the worker carries on.
4. Vendor text starting with "=" is not run as a spreadsheet formula.
5. A form posted without the session's CSRF token is rejected.

## Tasks
### Task 1: Parsing and checks
Files: `app/extract.py`, `tests/test_extract.py`.
Produces: `parse_fields(text: str) -> dict[str, str]`, `flags(fields) -> set[str]`, `TesseractExtractor().extract(path) -> dict[str, str]`.
- [ ] Failing tests  - [ ] Implement  - [ ] Pass  - [ ] Commit

### Task 2: Storage, worker, export
Files: `app/db.py`, `app/worker.py`, `app/export.py`, `tests/test_worker_export.py`.
Produces: `make_session(url)`, models `Firm`, `User`, `Document`; `process_next(Session, extractor) -> bool`; `to_csv(docs) -> str`, `to_xlsx(docs) -> bytes`.
- [ ] Failing tests  - [ ] Implement  - [ ] Pass  - [ ] Commit

### Task 3: Web app
Files: `app/main.py`, `app/templates/`, `tests/test_web.py`, `requirements.txt`, `README.md`.
Produces: `create_app(database_url, upload_dir, secret) -> FastAPI`.
- [ ] Failing tests  - [ ] Implement  - [ ] Pass  - [ ] End-to-end run  - [ ] Commit
