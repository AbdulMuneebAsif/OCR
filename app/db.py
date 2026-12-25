from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class Firm(Base):
    __tablename__ = "firms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    firm_id: Mapped[int] = mapped_column(ForeignKey("firms.id"))
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    firm: Mapped[Firm] = relationship()


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    firm_id: Mapped[int] = mapped_column(ForeignKey("firms.id"), index=True)
    filename: Mapped[str]
    path: Mapped[str]
    status: Mapped[str] = mapped_column(default="queued")  # queued, processing, review, approved, failed
    fields: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    firm: Mapped[Firm] = relationship()


def make_session(url: str) -> sessionmaker:
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    return sessionmaker(engine)
