import csv
import io

from openpyxl import Workbook

from app.extract import AMOUNTS, FIELDS

HEADER = [*FIELDS, "filename"]


def _safe(value: str) -> str:
    """Stop spreadsheet programs treating document text as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _cell(name: str, value: str):
    if name in AMOUNTS:
        try:
            return float(value)
        except ValueError:
            pass
    return _safe(value)


def _rows(documents):
    for doc in documents:
        values = {**doc.fields, "filename": doc.filename}
        yield [_cell(name, values.get(name, "")) for name in HEADER]


def to_csv(documents) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(HEADER)
    writer.writerows(_rows(documents))
    return out.getvalue()


def to_xlsx(documents) -> bytes:
    book = Workbook()
    book.active.append(HEADER)
    for row in _rows(documents):
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
