"""The history: one row for every action an agent asks for."""
import os
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Text, create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

# SQLite is one local file and needs no installation. To use PostgreSQL, set
# DATABASE_URL=postgresql://user:password@localhost/gateway
url = os.environ.get("DATABASE_URL", "sqlite:///gateway.db")
# Hosting companies write postgresql://, but SQLAlchemy needs the driver's name.
url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url)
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
    role: Mapped[str] = mapped_column(Text)
    tool: Mapped[str] = mapped_column(Text)
    # Private data is hidden in args, context and result.
    args: Mapped[dict] = mapped_column(JSON)
    context: Mapped[str] = mapped_column(Text, default="")

    # What the guard said: allow, ask_human or block, the points, and why.
    decision: Mapped[str] = mapped_column(Text)
    score: Mapped[int]
    reason: Mapped[str] = mapped_column(Text)

    # What happened next: checking, waiting, running, done, failed, rejected
    # or blocked.
    status: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(Text, default="")


def create_tables():
    Base.metadata.create_all(engine)
    columns = {column["name"] for column in inspect(engine).get_columns("actions")}
    if columns != set(Action.__table__.columns.keys()):
        raise RuntimeError(
            "The history was made by an older version of this project. "
            "Rename or delete gateway.db, then start again."
        )
