"""Run with: python -m app.worker"""
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, update

from app.db import Document, make_session
from app.extract import TesseractExtractor

log = logging.getLogger(__name__)


def process_next(Session, extractor) -> bool:
    """Extract one queued document. Returns False when the queue is empty."""
    with Session() as s:
        doc = s.scalars(select(Document).where(Document.status == "queued").order_by(Document.id)).first()
        if doc is None:
            return False
        # Claim it, so a second worker cannot process the same document.
        claimed = s.execute(update(Document).where(Document.id == doc.id, Document.status == "queued")
                            .values(status="processing"))
        s.commit()
        if claimed.rowcount != 1:
            return True
        try:
            doc.fields, doc.status = extractor.extract(Path(doc.path)), "review"
        except Exception:
            log.exception("document %s failed", doc.id)
            doc.status = "failed"
        s.commit()
        return True


def requeue_stuck(Session) -> None:
    """Retry documents left mid-read by a worker that stopped."""
    with Session() as s:
        s.execute(update(Document).where(Document.status == "processing").values(status="queued"))
        s.commit()


def purge_expired(Session, days: int) -> None:
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    with Session() as s:
        for doc in s.scalars(select(Document).where(Document.created_at < cutoff)):
            Path(doc.path).unlink(missing_ok=True)
            s.delete(doc)
        s.commit()


def main() -> None:
    Session = make_session(os.environ.get("DATABASE_URL", "sqlite:///app.db"))
    days = int(os.environ.get("RETENTION_DAYS", "90"))
    extractor = TesseractExtractor()
    requeue_stuck(Session)  # assumes a single worker
    while True:
        if not process_next(Session, extractor):
            purge_expired(Session, days)
            time.sleep(2)


if __name__ == "__main__":
    main()
