from PIL import Image, ImageDraw, ImageFont

from app.extract import FIELDS, TesseractExtractor, flags, parse_fields

SAMPLE = """Acme Supplies Ltd
Invoice No: INV-1042
Date: 2026-03-14
Subtotal: $1,000.00
Tax (10%): $100.00
Total: $1,100.00
"""


def test_parses_all_fields():
    assert parse_fields(SAMPLE) == {
        "vendor": "Acme Supplies Ltd", "date": "2026-03-14", "invoice_number": "INV-1042",
        "currency": "USD", "subtotal": "1000.00", "tax": "100.00", "total": "1100.00",
    }
    assert flags(parse_fields(SAMPLE)) == set()


def test_blank_input_invents_nothing():
    fields = parse_fields("")
    assert fields == dict.fromkeys(FIELDS, "")
    assert flags(fields) == {"vendor", "date", "total"}


def test_comma_decimals():
    assert parse_fields("Total: 1.234,56 EUR")["total"] == "1234.56"


def test_totals_that_do_not_add_up_are_flagged():
    fields = parse_fields(SAMPLE.replace("$1,100.00", "$1,900.00"))
    assert {"subtotal", "tax", "total"} <= flags(fields)


def test_non_numeric_amount_is_flagged():
    assert "total" in flags(parse_fields(SAMPLE) | {"total": "abc"})


def test_reads_a_rendered_invoice(tmp_path):
    image = Image.new("RGB", (900, 500), "white")
    ImageDraw.Draw(image).multiline_text((40, 40), SAMPLE, fill="black",
                                         font=ImageFont.load_default(32), spacing=16)
    path = tmp_path / "invoice.png"
    image.save(path)
    assert TesseractExtractor().extract(path)["total"] == "1100.00"
