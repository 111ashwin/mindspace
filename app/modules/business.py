import os, uuid
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from app.core.security import current
from app.core.permissions import require, ROLES
from app.db.session import db, Record
from app.db.business import (
    Assessment,
    Wallet,
    Ledger,
    Payment,
    Subscription,
    Usage,
    Audit,
)
from app.db.repository import rows, out, update, get, add
from app.services.business import now, lock, wallet, move, plan, PLANS

router = APIRouter()


class Answers(BaseModel):
    mood: int = Field(ge=1, le=5)
    rest: int = Field(ge=1, le=5)
    connection: int = Field(ge=1, le=5)


@router.get("/wellness/questionnaire")
def questionnaire():
    return {
        "version": 1,
        "questions": ["mood", "rest", "connection"],
        "scale": [1, 5],
        "clinical": False,
    }


@router.post("/wellness/results")
def assess(p: Answers, u=Depends(current), s=Depends(db)):
    score = sum(p.model_dump().values())
    r = Assessment(
        user_id=u.id, answers=p.model_dump(), score=score, created_at=now().isoformat()
    )
    s.add(r)
    s.commit()
    return {
        "id": r.id,
        "score": score,
        "clinical": False,
        "recommendation": (
            "Consider talking to someone you trust"
            if score <= 7
            else "Continue checking in with yourself"
        ),
    }


@router.get("/wellness/results")
def results(u=Depends(current), s=Depends(db)):
    return [
        {"id": r.id, "answers": r.answers, "score": r.score, "created_at": r.created_at}
        for r in s.scalars(
            select(Assessment)
            .where(Assessment.user_id == u.id)
            .order_by(Assessment.id.desc())
            .limit(100)
        )
    ]


@router.get("/notifications/unread-count")
def unread(u=Depends(current), s=Depends(db)):
    return {"count": sum(not r.data.get("read") for r in rows(s, "notification", u.id))}


@router.post("/notifications/read-all")
def read_all(u=Depends(current), s=Depends(db)):
    for r in rows(s, "notification", u.id):
        update(r, read=True)
    s.commit()
    return {"ok": True}


class UserChange(BaseModel):
    disabled: bool | None = None
    role: str | None = None


@router.patch("/admin/users/{id}")
def change(id: int, p: UserChange, u=Depends(require("manage_users")), s=Depends(db)):
    if id == u.id:
        raise HTTPException(409, "Cannot modify own account")
    r = get(s, "user", id)
    s.refresh(r, with_for_update=True)
    if r.data.get("role") == "admin" or p.role == "admin":
        raise HTTPException(403, "Admin changes require offline provisioning")
    if p.role is not None and p.role not in ROLES:
        raise HTTPException(422, "Unknown role")
    changes = p.model_dump(exclude_none=True)
    update(r, **changes)
    if p.disabled:
        for x in rows(s, "refresh", id):
            s.delete(x)
    s.add(
        Audit(actor=u.id, target=id, action=str(changes), created_at=now().isoformat())
    )
    s.commit()
    return {"id": id, "role": r.data["role"], "disabled": r.data.get("disabled", False)}


@router.get("/admin/audit")
def audit(u=Depends(require("manage_users")), s=Depends(db)):
    return [
        {
            "actor": r.actor,
            "target": r.target,
            "action": r.action,
            "created_at": r.created_at,
        }
        for r in s.scalars(select(Audit).order_by(Audit.id.desc()).limit(100))
    ]


@router.get("/users/me/permissions")
def permissions(u=Depends(current)):
    return sorted(ROLES.get(u.data["role"], set()))


@router.get("/wallet")
def balance(u=Depends(current), s=Depends(db)):
    w = s.get(Wallet, u.id)
    return {
        "balance": w.balance if w else 0,
        "currency": "INR",
        "unit": "paise",
        "transactions": [
            {"id": r.id, "amount": r.amount, "reference": r.reference}
            for r in s.scalars(
                select(Ledger)
                .where(Ledger.user_id == u.id)
                .order_by(Ledger.id.desc())
                .limit(100)
            )
        ],
        "payments_enabled": False,
    }


class Order(BaseModel):
    amount: int = Field(ge=100, le=1000000)


@router.post("/payments/orders")
def order(p: Order, u=Depends(current), s=Depends(db)):
    if os.getenv("ENABLE_TEST_PAYMENTS") != "1":
        raise HTTPException(503, "Test payments disabled")
    r = Payment(user_id=u.id, amount=p.amount, status="PENDING")
    s.add(r)
    s.commit()
    return {"id": r.id, "amount": r.amount, "status": r.status, "test": True}


@router.post("/admin/payments/{id}/test-confirm")
def confirm(id: int, u=Depends(require("test_payments")), s=Depends(db)):
    if os.getenv("ENABLE_TEST_PAYMENTS") != "1":
        raise HTTPException(503, "Test payments disabled")
    r = s.get(Payment, id)
    if not r:
        raise HTTPException(404, "Order not found")
    lock(s, r.user_id)
    s.refresh(r, with_for_update=True)
    if r.status == "PENDING":
        move(s, r.user_id, r.amount, f"test-payment:{id}")
        r.status = "PAID"
        s.commit()
    return {"status": r.status, "test": True}


@router.get("/subscriptions/plans")
def plans():
    return [
        {"id": k, **v, "currency": "INR", "unit": "paise"} for k, v in PLANS.items()
    ]


@router.get("/subscriptions/me")
def subscription(u=Depends(current), s=Depends(db)):
    p = plan(s, u.id)
    usage = s.get(Usage, (u.id, now().date().isoformat()))
    return {
        "plan": p,
        "used": usage.count if usage else 0,
        "limit": PLANS[p]["daily_chats"],
    }


@router.post("/subscriptions/plus")
def purchase(u=Depends(current), s=Depends(db)):
    lock(s, u.id)
    if plan(s, u.id) == "plus":
        raise HTTPException(409, "Already subscribed")
    move(s, u.id, -PLANS["plus"]["price"], f"subscription:{uuid.uuid4()}")
    s.merge(
        Subscription(
            user_id=u.id, plan="plus", expires=(now() + timedelta(days=30)).isoformat()
        )
    )
    s.commit()
    return {"plan": "plus"}


@router.post("/presence/heartbeat")
def heartbeat(u=Depends(current)):
    try:
        import redis

        client = redis.Redis.from_url(
            os.environ["REDIS_URL"], socket_timeout=2, socket_connect_timeout=2
        )
        client.set(f"mindspace:presence:{u.id}", now().isoformat(), ex=60)
    except Exception:
        raise HTTPException(503, "Presence unavailable")
    return {"online": True, "ttl_seconds": 60}


@router.get("/presence/me")
def presence(u=Depends(current)):
    try:
        import redis

        client = redis.Redis.from_url(
            os.environ["REDIS_URL"], socket_timeout=2, socket_connect_timeout=2
        )
        return {"online": bool(client.exists(f"mindspace:presence:{u.id}"))}
    except Exception:
        raise HTTPException(503, "Presence unavailable")
