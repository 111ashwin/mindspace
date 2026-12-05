import os
from sqlalchemy import create_engine, Integer, String, JSON, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
class Base(DeclarativeBase): pass
class Record(Base):
    __tablename__ = 'records'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    owner: Mapped[int] = mapped_column(Integer, index=True)
    key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    data: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (UniqueConstraint('kind','key'),)
engine = create_engine(os.getenv('DATABASE_URL','sqlite:///./mindspace.db'))
Session = sessionmaker(engine, expire_on_commit=False)
def db():
    with Session() as s:
        yield s

# Register relational models for bootstrap and Alembic.
from app.db import chat_models
from app.db import business
from app.db import notification
from app.db import rbac
from app.db import subscription_plan
from app.db import entities

if engine.dialect.name == "sqlite":
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
