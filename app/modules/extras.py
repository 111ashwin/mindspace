from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.security import current, admin
from app.db.repository import *
from app.db.session import db

router = APIRouter()


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Expert(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    specialty: str
    verified: bool = False


class Slot(BaseModel):
    start: str
    end: str


@router.post("/admin/experts")
def expert(p: Expert, u=Depends(admin), s=Depends(db)):
    r = add(s, "expert", u.id, p.model_dump())
    s.commit()
    return out(r)


@router.get("/experts")
def experts(u=Depends(current), s=Depends(db)):
    return [out(r) for r in rows(s, "expert") if r.data["verified"]]


@router.post("/admin/experts/{id}/slots")
def slot(id: int, p: Slot, u=Depends(admin), s=Depends(db)):
    get(s, "expert", id)
    r = add(s, "slot", id, p.model_dump())
    s.commit()
    return out(r)


@router.get("/experts/{id}/slots")
def slots(id: int, u=Depends(current), s=Depends(db)):
    return [
        out(r)
        for r in rows(s, "slot", id)
        if not any(
            b.data["slot"] == r.id and b.data["status"] == "BOOKED" for b in rows(s, "booking")
        )
    ]


@router.post("/bookings/{slot_id}")
def book(slot_id: int, u=Depends(current), s=Depends(db)):
    from sqlalchemy.exc import IntegrityError

    r = get(s, "slot", slot_id)
    if not get(s, "expert", r.owner).data["verified"]:
        raise HTTPException(409, "Expert unavailable")
    try:
        b = add(s, "booking", u.id, {"slot": slot_id, "status": "BOOKED"}, str(slot_id))
        s.commit()
        return out(b)
    except IntegrityError:
        raise HTTPException(409, "Slot unavailable")


@router.get("/bookings")
def bookings(u=Depends(current), s=Depends(db)):
    return [out(r) for r in rows(s, "booking", u.id)]


@router.get("/wallet")
def wallet(u=Depends(current), s=Depends(db)):
    return {"balance": 0, "transactions": [], "payments_enabled": False}


@router.get("/subscriptions/plans")
def plans():
    return [{"id": "free", "price": 0, "enabled": True}]


@router.get("/notifications")
def notifications(u=Depends(current), s=Depends(db)):
    return [out(r) for r in rows(s, "notification", u.id)]


@router.post("/community/posts")
def post(p: Text, u=Depends(current), s=Depends(db)):
    r = add(s, "post", u.id, {"text": p.text, "status": "PENDING"})
    s.commit()
    return out(r)


@router.post("/admin/posts/{id}/approve")
def publish(id: int, u=Depends(admin), s=Depends(db)):
    r = get(s, "post", id)
    update(r, status="PUBLISHED")
    s.commit()
    return out(r)


@router.get("/community/posts")
def feed(u=Depends(current), s=Depends(db)):
    from app.modules.peer import blocked

    return [
        out(r)
        for r in rows(s, "post")
        if r.data["status"] == "PUBLISHED" and not blocked(s, u.id, r.owner)
    ][-100:]


@router.get("/assessments")
def assessments():
    return [
        {
            "id": "checkin",
            "questions": ["How would you rate your mood today?", "How rested do you feel?"],
            "scale": [1, 5],
            "clinical": False,
        }
    ]


class Checkin(BaseModel):
    mood: int = Field(ge=1, le=5)
    rest: int = Field(ge=1, le=5)


@router.post("/assessments/checkin")
def checkin(p: Checkin, u=Depends(current), s=Depends(db)):
    r = add(s, "checkin", u.id, p.model_dump())
    s.commit()
    return {**out(r), "clinical": False}


@router.post("/companion/messages")
def companion(p: Text, u=Depends(current)):
    raise HTTPException(503, "AI provider not configured; not an emergency service")


@router.post("/payments/verify")
def payment(u=Depends(current)):
    raise HTTPException(503, "Payment provider not configured")
