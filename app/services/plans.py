from fastapi import HTTPException
from sqlalchemy import select

from app.db.subscription_plan import SubscriptionPlan


DEFAULTS = {"free": (0, 3, 30), "plus": (19900, 20, 30)}


def seed_plans(s):
    for code, (price, daily_chats, duration_days) in DEFAULTS.items():
        if s.get(SubscriptionPlan, code) is None:
            s.add(SubscriptionPlan(code=code, price=price, daily_chats=daily_chats,
                                   duration_days=duration_days))
    s.flush()


def get_plan(s, code):
    row = s.get(SubscriptionPlan, code)
    if row is None:
        raise HTTPException(503, "Subscription plan configuration missing")
    return row


def list_plans(s):
    return s.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.code)).all()
