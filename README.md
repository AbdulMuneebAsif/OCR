# Invoice to spreadsheet

Upload invoices or receipts, check the extracted fields, export approved rows.
The older console tools are in `pythonFiles/`.

## Run
Needs Python 3.10+ and [Tesseract](https://github.com/tesseract-ocr/tesseract).

    pip install -r requirements.txt
    export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
    export INSECURE_COOKIES=1          # local HTTP only
    uvicorn --factory app.main:from_env
    python -m app.worker               # in a second terminal, same folder

Settings: `DATABASE_URL` (default SQLite; `postgresql+psycopg://...` for PostgreSQL),
`UPLOAD_DIR`, `RETENTION_DAYS` (default 90).

## Test
    pytest

## Before real customers
- Measure accuracy on real documents. The parser handles simple English layouts only.
- Serve over HTTPS, with disk encryption and a request size limit at the proxy.
- Add login rate limiting, password reset and database migrations.
