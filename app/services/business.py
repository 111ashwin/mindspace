from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from fastapi import HTTPException
from app.db.session import Record
from app.db.business import Wallet, Ledger, Subscription, Usage

PLANS = {
    "free": {"price": 0, "daily_chats": 3},
    "plus": {"price": 19900, "daily_chats": 20},
}


def now():
    return datetime.now(timezone.utc)


def lock(s, uid):
    return s.scalar(select(Record).where(Record.id == uid).with_for_update())


def wallet(s, uid):
    w = s.get(Wallet, uid)
    if not w:
        w = Wallet(user_id=uid, balance=0)
        s.add(w)
        s.flush()
    return w


def move(s, uid, amount, reference):
    w = wallet(s, uid)
    if w.balance + amount < 0:
        raise HTTPException(409, "Insufficient balance")
    w.balance += amount
    s.add(Ledger(user_id=uid, amount=amount, reference=reference))
    s.flush()
    return w


def plan(s, uid):
    p = s.get(Subscription, uid)
    return p.plan if p and datetime.fromisoformat(p.expires) > now() else "free"


def consume(s, uid):
    day = now().date().isoformat()
    r = s.get(Usage, (uid, day))
    if not r:
        r = Usage(user_id=uid, day=day, count=0)
        s.add(r)
    if r.count >= PLANS[plan(s, uid)]["daily_chats"]:
        raise HTTPException(429, "Daily chat quota reached")
    r.count += 1
    s.flush()
