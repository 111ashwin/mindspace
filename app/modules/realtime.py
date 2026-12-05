import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from app.core.security import decode
from app.db.session import Session, Record
from app.modules.peer import access, messages, send, Message, blocked

router = APIRouter()


@router.websocket("/ws/chat/{id}")
async def chat(ws: WebSocket, id: int):
    # Authenticate in first frame, never in URL. Poll durable storage so workers share messages.
    await ws.accept()
    try:
        auth = await asyncio.wait_for(ws.receive_json(), 10)
        token = auth.get("token", "")
        uid = int(decode(token, "access")["sub"])
        seen = None
        while True:
            with Session() as s:
                decode(token, "access")
                u = s.get(Record, uid)
                if not u or u.kind != "user" or u.data.get("disabled"):
                    raise HTTPException(401)
                c = access(s, id, u)
                if c.data["status"] != "ACTIVE" or blocked(
                    s, c.owner, c.data["listener"]
                ):
                    await ws.close(1008)
                    return
                history = messages(id, u, s)
            if history != seen:
                await ws.send_json({"type": "messages", "messages": history})
                seen = history
            try:
                payload = await asyncio.wait_for(ws.receive_json(), 1)
            except asyncio.TimeoutError:
                continue
            if payload.get("type") == "message":
                with Session() as s:
                    u = s.get(Record, uid)
                    result = send(id, Message(text=payload.get("text")), u, s)
                await ws.send_json({"type": "ack", "message": result})
    except WebSocketDisconnect:
        pass
    except (HTTPException, ValueError, TypeError, AttributeError, asyncio.TimeoutError):
        await ws.close(1008)
