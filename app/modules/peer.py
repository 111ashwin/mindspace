from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete

from app.core.permissions import require, assign, roles_for
from app.core.security import current, admin
from app.db.chat_models import ActiveParticipant
from app.db.repository import *
from app.db.session import db

router = APIRouter()

TOPICS = ["relationships", "work", "family", "studies", "stress", "loneliness", "other"]
MOODS = ["sad", "anxious", "angry", "lonely", "stressed", "happy", "neutral"]


class Profile(BaseModel):
    alias: str = Field(min_length=2, max_length=40)
    language: str = Field(min_length=2, max_length=10)


class Mood(BaseModel):
    mood: str


class Topics(BaseModel):
    topics: list[str] = Field(min_length=1, max_length=7)
    language: str = "en"


class Availability(BaseModel):
    available: bool


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Feedback(BaseModel):
    rating: int = Field(ge=1, le=5)
    favorite: bool = False


@router.get("/users/me")
def me(u=Depends(current)):
    return {"id": u.id, **{k: v for k, v in u.data.items() if k != "password"}}


@router.patch("/users/me")
def profile(p: Profile, u=Depends(current), s=Depends(db)):
    update(u, **p.model_dump())
    s.commit()
    return me(u)


@router.get("/moods")
def moods():
    return MOODS


@router.get("/topics")
def topics():
    return TOPICS


@router.post("/moods/log")
def mood(p: Mood, u=Depends(current), s=Depends(db)):
    if p.mood not in MOODS:
        raise HTTPException(422, "Unknown mood")
    r = add(s, "mood", u.id, p.model_dump())
    s.commit()
    return out(r)


@router.post("/listeners/apply")
def apply(p: Topics, u=Depends(current), s=Depends(db)):
    if not set(p.topics) <= set(TOPICS):
        raise HTTPException(422, "Unknown topic")
    if rows(s, "listener", u.id):
        raise HTTPException(409, "Already applied")
    r = add(
        s,
        "listener",
        u.id,
        {**p.model_dump(), "approved": False, "available": False},
        str(u.id),
    )
    s.commit()
    return out(r)


@router.post("/admin/listeners/{id}/approve")
def approve(id: int, u=Depends(admin), s=Depends(db)):
    r = get(s, "listener", id)
    update(r, approved=True)
    account = get(s, "user", r.owner)
    s.refresh(account, with_for_update=True)
    assign(s, account.id, roles_for(s, account.id) | {"listener"})
    if account.data["role"] == "user":
        update(account, role="listener")
    s.commit()
    return out(r)


@router.patch("/listeners/availability")
def availability(p: Availability, u=Depends(require("listen")), s=Depends(db)):
    rr = rows(s, "listener", u.id)
    if not rr or not rr[0].data["approved"]:
        raise HTTPException(403, "Approval required")
    update(rr[0], available=p.available)
    s.commit()
    return out(rr[0])


from app.services.matching import blocked, allocate


@router.post("/matching/request")
def match(p: Topics, u=Depends(current), s=Depends(db)):
    return allocate(s, u, p)


def access(s, id, u):
    c = get(s, "chat", id)
    if u.id not in (c.owner, c.data["listener"]):
        raise HTTPException(403, "Forbidden")
    return c


@router.get("/chat/sessions")
def sessions(u=Depends(current), s=Depends(db)):
    return [
        {
            "id": r.id,
            "status": r.data["status"],
            "role": "seeker" if r.owner == u.id else "listener",
        }
        for r in rows(s, "chat")
        if u.id in (r.owner, r.data["listener"])
    ]


@router.get("/chat/{id}/messages")
def messages(id: int, u=Depends(current), s=Depends(db)):
    access(s, id, u)
    return [
        {"id": r.id, "text": r.data["text"], "mine": r.owner == u.id}
        for r in rows(s, "message")
        if r.data["chat"] == id
    ][-100:]


@router.post("/chat/{id}/messages")
def send(id: int, p: Message, u=Depends(current), s=Depends(db)):
    c = access(s, id, u)
    s.refresh(c, with_for_update=True)
    if c.data["status"] != "ACTIVE" or blocked(s, c.owner, c.data["listener"]):
        raise HTTPException(409, "Chat closed")
    r = add(s, "message", u.id, {"chat": id, "text": p.text})
    s.commit()
    return {"id": r.id, "text": p.text, "mine": True}


@router.post("/chat/{id}/end")
def end(id: int, u=Depends(current), s=Depends(db)):
    c = access(s, id, u)
    s.refresh(c, with_for_update=True)
    update(c, status="COMPLETED")
    s.execute(delete(ActiveParticipant).where(ActiveParticipant.chat_id == id))
    s.commit()
    return {"status": "COMPLETED"}


@router.post("/chat/{id}/feedback")
def feedback(id: int, p: Feedback, u=Depends(current), s=Depends(db)):
    c = access(s, id, u)
    if c.owner != u.id or c.data["status"] != "COMPLETED":
        raise HTTPException(409, "Feedback unavailable")
    if any(r.data["chat"] == id for r in rows(s, "feedback", u.id)):
        raise HTTPException(409, "Already rated")
    r = add(s, "feedback", u.id, {"chat": id, **p.model_dump()}, str(id))
    s.commit()
    return out(r)


@router.post("/blocks/{peer}")
def block(peer: int, u=Depends(current), s=Depends(db)):
    get(s, "user", peer)
    if peer == u.id:
        raise HTTPException(422, "Cannot block self")
    if not any(r.data["peer"] == peer for r in rows(s, "block", u.id)):
        add(s, "block", u.id, {"peer": peer}, f"{u.id}:{peer}")
    s.commit()
    return {"ok": True}


@router.post("/chat/{id}/report")
def report(id: int, p: Message, u=Depends(current), s=Depends(db)):
    access(s, id, u)
    r = add(s, "report", u.id, {"chat": id, "reason": p.text, "status": "OPEN"})
    s.commit()
    return {"id": r.id}


@router.get("/admin/reports")
def reports(u=Depends(require("moderate")), s=Depends(db)):
    return [out(r) for r in rows(s, "report")]
