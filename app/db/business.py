from sqlalchemy import (
    ForeignKey,
    String,
    Integer,
    Boolean,
    JSON,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class Assessment(Base):
    __tablename__ = "wellness_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), index=True)
    answers: Mapped[dict] = mapped_column(JSON)
    score: Mapped[int]
    created_at: Mapped[str] = mapped_column(String(40))


class Wallet(Base):
    __tablename__ = "wallet_accounts"
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    balance: Mapped[int] = mapped_column(default=0)
    __table_args__ = (CheckConstraint("balance >= 0"),)


class Ledger(Base):
    __tablename__ = "wallet_ledger"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), index=True)
    amount: Mapped[int]
    reference: Mapped[str] = mapped_column(String(120), unique=True)


class Payment(Base):
    __tablename__ = "payment_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), index=True)
    amount: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="PENDING")


class Subscription(Base):
    __tablename__ = "subscription_accounts"
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    plan: Mapped[str] = mapped_column(String(20))
    expires: Mapped[str] = mapped_column(String(40))


class Usage(Base):
    __tablename__ = "daily_chat_usage"
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    count: Mapped[int] = mapped_column(default=0)


class Audit(Base):
    __tablename__ = "admin_audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[int] = mapped_column(ForeignKey("records.id"))
    target: Mapped[int] = mapped_column(ForeignKey("records.id"))
    action: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[str] = mapped_column(String(40))
