import io

from openpyxl import load_workbook

from app.db import Document, Firm, make_session
from app.export import to_csv, to_xlsx
from app.worker import process_next


class FakeExtractor:
    def extract(self, path):
        if "bad" in str(path):
            raise ValueError("corrupt")
        return {"vendor": "Acme", "total": "10.00"}


def test_worker_processes_and_survives_bad_files(tmp_path):
    Session = make_session(f"sqlite:///{tmp_path}/t.db")
    with Session() as s:
        firm = Firm(name="A")
        s.add_all([Document(firm=firm, filename="bad.png", path="bad.png"),
                   Document(firm=firm, filename="ok.png", path="ok.png")])
        s.commit()
    assert process_next(Session, FakeExtractor())
    assert process_next(Session, FakeExtractor())
    assert not process_next(Session, FakeExtractor())
    with Session() as s:
        bad, ok = s.query(Document).order_by(Document.id)
        assert (bad.status, ok.status) == ("failed", "review")
        assert ok.fields["vendor"] == "Acme"


def test_exports_neutralise_formulas():
    doc = Document(filename="a.png", fields={"vendor": "=HYPERLINK(1)", "total": "-5.00"})
    assert "'=HYPERLINK(1)" in to_csv([doc])
    sheet = load_workbook(io.BytesIO(to_xlsx([doc]))).active
    assert sheet["A2"].value == "'=HYPERLINK(1)"
    assert sheet["G2"].value == -5
