from app.core.permissions import require
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from app.core.security import current, admin
from app.db.session import db, Record
from app.db.repository import add, get, owned, rows, out, update
from app.modules.peer import Topics, access, blocked
from app.services.matching import allocate

router = APIRouter()


def now():
    return datetime.now(timezone.utc)


def lock(s, u):
    s.execute(select(Record).where(Record.id == u.id).with_for_update()).all()


def notify(s, uid, kind):
    add(s, "notification", uid, {"type": kind, "read": False})


@router.post("/matching/queue")
def enqueue(p: Topics, u=Depends(current), s=Depends(db)):
    from app.services.matching import TOPICS

    if not set(p.topics) <= set(TOPICS):
        raise HTTPException(422, "Unknown topic")
    lock(s, u)
    for r in rows(s, "queue", u.id):
        if r.data["status"] == "SEARCHING":
            if datetime.fromisoformat(r.data["expires"]) > now():
                return out(r)
            update(r, status="EXPIRED")
    r = add(
        s,
        "queue",
        u.id,
        {
            **p.model_dump(),
            "status": "SEARCHING",
            "expires": (now() + timedelta(minutes=5)).isoformat(),
            "session_id": None,
        },
    )
    s.commit()
    return out(r)


@router.get("/matching/queue/{id}")
def queue_status(id: int, u=Depends(current), s=Depends(db)):
    r = owned(s, "queue", id, u)
    return out(r)


@router.post("/matching/queue/{id}/retry")
def retry(id: int, u=Depends(current), s=Depends(db)):
    r = owned(s, "queue", id, u)
    s.refresh(r, with_for_update=True)
    if r.data["status"] != "SEARCHING":
        return out(r)
    if datetime.fromisoformat(r.data["expires"]) <= now():
        update(r, status="EXPIRED")
        s.commit()
        return out(r)
    result = allocate(s, u, Topics(**r.data), commit=False)
    if result["status"] == "MATCHED":
        update(r, **result)
        notify(s, u.id, "MATCHED")
    s.commit()
    return out(r)


@router.post("/matching/queue/{id}/cancel")
def cancel_queue(id: int, u=Depends(current), s=Depends(db)):
    r = owned(s, "queue", id, u)
    s.refresh(r, with_for_update=True)
    if r.data["status"] == "SEARCHING":
        update(r, status="CANCELLED")
    s.commit()
    return out(r)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/community/posts/{id}/comments")
def comment(id: int, p: Text, u=Depends(current), s=Depends(db)):
    r = get(s, "post", id)
    if r.data["status"] != "PUBLISHED" or blocked(s, u.id, r.owner):
        raise HTTPException(404, "Post unavailable")
    c = add(s, "comment", u.id, {"post_id": id, "text": p.text, "status": "PENDING"})
    s.commit()
    return out(c)


@router.post("/admin/comments/{id}/approve")
def approve_comment(id: int, u=Depends(require("moderate")), s=Depends(db)):
    r = get(s, "comment", id)
    update(r, status="PUBLISHED")
    s.commit()
    return out(r)


@router.get("/community/posts/{id}/comments")
def comments(id: int, u=Depends(current), s=Depends(db)):
    r = get(s, "post", id)
    if r.data["status"] != "PUBLISHED" or blocked(s, u.id, r.owner):
        raise HTTPException(404, "Post unavailable")
    return [
        out(c)
        for c in rows(s, "comment")
        if c.data["post_id"] == id
        and c.data["status"] == "PUBLISHED"
        and not blocked(s, u.id, c.owner)
    ]


@router.put("/community/posts/{id}/like")
def like(id: int, u=Depends(current), s=Depends(db)):
    r = get(s, "post", id)
    if r.data["status"] != "PUBLISHED" or blocked(s, u.id, r.owner):
        raise HTTPException(404, "Post unavailable")
    lock(s, u)
    if not any(x.data["post_id"] == id for x in rows(s, "like", u.id)):
        add(s, "like", u.id, {"post_id": id}, f"{u.id}:{id}")
    s.commit()
    return {"liked": True}


@router.delete("/community/posts/{id}/like")
def unlike(id: int, u=Depends(current), s=Depends(db)):
    lock(s, u)
    for r in rows(s, "like", u.id):
        if r.data["post_id"] == id:
            s.delete(r)
    s.commit()
    return {"liked": False}


@router.patch("/notifications/{id}/read")
def read_notification(id: int, u=Depends(current), s=Depends(db)):
    r = owned(s, "notification", id, u)
    update(r, read=True)
    s.commit()
    return out(r)


@router.get("/moods/history")
def mood_history(u=Depends(current), s=Depends(db)):
    return [out(r) for r in rows(s, "mood", u.id)]


@router.get("/assessments/history")
def assessment_history(u=Depends(current), s=Depends(db)):
    return [out(r) for r in rows(s, "checkin", u.id)]


ACTIVITIES = {
    "grounding": "Notice five things you can see and four things you can feel.",
    "journal": "Write about one thing you appreciated today.",
    "walk": "Take a comfortable short walk if safe for you.",
}


@router.get("/self-care/activities")
def activities():
    return [{"id": k, "instruction": v} for k, v in ACTIVITIES.items()]


@router.post("/self-care/activities/{id}/complete")
def complete(id: str, u=Depends(current), s=Depends(db)):
    if id not in ACTIVITIES:
        raise HTTPException(404, "Activity not found")
    r = add(s, "activity", u.id, {"activity_id": id, "completed_at": now().isoformat()})
    s.commit()
    return out(r)


@router.get("/self-care/history")
def history(u=Depends(current), s=Depends(db)):
    return [out(r) for r in rows(s, "activity", u.id)]


class Reschedule(BaseModel):
    slot_id: int


@router.post("/bookings/{id}/reschedule")
def reschedule(id: int, p: Reschedule, u=Depends(current), s=Depends(db)):
    b = owned(s, "booking", id, u)
    s.refresh(b, with_for_update=True)
    if b.data["status"] != "BOOKED":
        raise HTTPException(409, "Booking inactive")
    slot = get(s, "slot", p.slot_id)
    s.refresh(slot, with_for_update=True)
    if not get(s, "expert", slot.owner).data["verified"]:
        raise HTTPException(409, "Expert unavailable")
    if any(
        x.id != b.id and x.data["slot"] == slot.id and x.data["status"] == "BOOKED"
        for x in rows(s, "booking")
    ):
        raise HTTPException(409, "Slot unavailable")
    update(b, slot=slot.id)
    b.key = str(slot.id)
    notify(s, u.id, "BOOKING_RESCHEDULED")
    s.commit()
    return out(b)


@router.get("/admin/users")
def users(u=Depends(admin), s=Depends(db)):
    return [
        {
            "id": r.id,
            "alias": r.data["alias"],
            "role": r.data["role"],
            "disabled": r.data.get("disabled", False),
        }
        for r in rows(s, "user")
    ]
