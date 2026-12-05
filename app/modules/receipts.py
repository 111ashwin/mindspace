from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.security import current
from app.db.chat_models import Receipt
from app.db.repository import get
from app.db.session import db
from app.modules.peer import access, blocked

router = APIRouter()


class ReadRequest(BaseModel):
    message_id: int = Field(gt=0)


@router.post("/chat/{id}/read")
def mark_read(id: int, p: ReadRequest, u=Depends(current), s=Depends(db)):
    c = access(s, id, u)
    s.refresh(c, with_for_update=True)
    if blocked(s, c.owner, c.data["listener"]):
        raise HTTPException(403, "Blocked")
    m = get(s, "message", p.message_id)
    if m.data["chat"] != id:
        raise HTTPException(422, "Message belongs to another chat")
    r = s.get(Receipt, (id, u.id))
    if r is None:
        r = Receipt(chat_id=id, user_id=u.id, message_id=m.id)
        s.add(r)
    else:
        r.message_id = max(r.message_id, m.id)
    s.commit()
    return {"message_id": r.message_id}


@router.get("/chat/{id}/read")
def read_status(id: int, u=Depends(current), s=Depends(db)):
    c = access(s, id, u)
    if blocked(s, c.owner, c.data["listener"]):
        raise HTTPException(403, "Blocked")
    return [
        {"mine": r.user_id == u.id, "message_id": r.message_id}
        for r in s.scalars(select(Receipt).where(Receipt.chat_id == id))
    ]
