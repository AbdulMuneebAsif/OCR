"""Turn an invoice image or PDF into fields. Swap TesseractExtractor to change engines."""
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol

import pypdfium2
import pytesseract
from PIL import Image

FIELDS = ("vendor", "date", "invoice_number", "currency", "subtotal", "tax", "total")
AMOUNTS = ("subtotal", "tax", "total")
REQUIRED = ("vendor", "date", "total")
MAX_PAGES = 10

AMOUNT = r"(\d[\d.,]*[.,]\d{2}|\d+)(?![\d%])"
CURRENCIES = {"$": "USD", "€": "EUR", "£": "GBP", "USD": "USD", "EUR": "EUR",
              "GBP": "GBP", "PKR": "PKR", "AED": "AED"}


class Extractor(Protocol):
    def extract(self, path: Path) -> dict[str, str]: ...


def _number(text: str) -> str:
    """'1.234,56' and '1,234.56' both become '1234.56'."""
    if len(text) > 3 and text[-3] in ".,":
        whole, cents = text[:-3], text[-2:]
    else:
        whole, cents = text, "00"
    return f"{re.sub(r'[.,]', '', whole)}.{cents}"


def _first(pattern: str, text: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else ""


def _amount(label: str, text: str) -> str:
    # Last match wins: the grand total is printed after any earlier "total".
    found = re.findall(rf"^\s*(?:{label})\b.*?{AMOUNT}\D*$", text, re.IGNORECASE | re.MULTILINE)
    return _number(found[-1]) if found else ""


def parse_fields(text: str) -> dict[str, str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    vendor = next((l for l in lines if not re.match(r"(tax )?invoice\b|receipt\b", l, re.I)), "")
    currency = re.search(r"USD|EUR|GBP|PKR|AED|[$€£]", text)
    return {
        "vendor": vendor if re.search(r"[A-Za-z]{2}", vendor) and ":" not in vendor else "",
        "date": _first(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}"
                       r"|\d{1,2} [A-Z][a-z]+ \d{4})\b", text),
        "invoice_number": _first(r"invoice\s*(?:no\.?|number|#)\s*[:#]?\s*([A-Z0-9/-]*\d[A-Z0-9/-]*)", text),
        "currency": CURRENCIES[currency.group()] if currency else "",
        "subtotal": _amount(r"sub\s*-?total", text),
        "tax": _amount(r"(?:sales )?tax(?! invoice)|vat|gst", text),
        "total": _amount(r"(?:grand )?total|amount due|balance due", text),
    }


def _decimal(value: str) -> Decimal | None:
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def flags(fields: dict[str, str]) -> set[str]:
    """Fields a person should check: missing, malformed or inconsistent."""
    bad = {name for name in REQUIRED if not fields.get(name)}
    amounts = {name: _decimal(fields[name]) for name in AMOUNTS if fields.get(name)}
    bad |= {name for name, value in amounts.items() if value is None}
    if len(amounts) == 3 and None not in amounts.values():
        if abs(amounts["subtotal"] + amounts["tax"] - amounts["total"]) > Decimal("0.01"):
            bad |= set(AMOUNTS)
    return bad


def _pages(path: Path):
    if path.suffix.lower() != ".pdf":
        with Image.open(path) as image:
            yield image
        return
    pdf = pypdfium2.PdfDocument(path)
    try:
        if len(pdf) > MAX_PAGES:
            raise ValueError(f"PDF has more than {MAX_PAGES} pages")
        for page in pdf:
            yield page.render(scale=3).to_pil()
    finally:
        pdf.close()


class TesseractExtractor:
    def extract(self, path: Path) -> dict[str, str]:
        text = "\n".join(pytesseract.image_to_string(page, timeout=60) for page in _pages(Path(path)))
        return parse_fields(text)
