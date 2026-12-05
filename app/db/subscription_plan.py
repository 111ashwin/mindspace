from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    price: Mapped[int]
    daily_chats: Mapped[int]
    duration_days: Mapped[int]
    __table_args__ = (
        CheckConstraint("price >= 0"),
        CheckConstraint("daily_chats > 0"),
        CheckConstraint("duration_days > 0"),
    )
