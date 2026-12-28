"""The history: one row for every action an agent asks for."""
import os
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

# SQLite is one local file and needs no installation. To use PostgreSQL, set
# DATABASE_URL=postgresql+psycopg://user:password@localhost/gateway
engine = create_engine(os.environ.get("DATABASE_URL", "sqlite:///gateway.db"))
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Action(Base):
    __tablename__ = "actions"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    agent: Mapped[str] = mapped_column(Text)
    tool: Mapped[str] = mapped_column(Text)
    args: Mapped[dict] = mapped_column(JSON)

    # What the guard said: allow, ask_human or block, and why.
    decision: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)

    # What happened next: waiting, running, done, failed, rejected or blocked.
    status: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(Text, default="")
