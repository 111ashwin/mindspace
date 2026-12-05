from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


class ActiveParticipant(Base):
    __tablename__ = "active_participants"
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("records.id"), index=True)


class Receipt(Base):
    __tablename__ = "chat_receipts"
    chat_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("records.id"), primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("records.id"))
