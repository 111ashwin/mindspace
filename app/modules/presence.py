from app.db.entities import User
import asyncio
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, HTTPException, Query
from app.core.security import current, decode
from app.core.permissions import permissions_for
from app.db.session import Session, Record
from app.services.presence import disconnect, client, status

router = APIRouter()


@router.delete("/presence/devices/{device}")
def leave(device: str, u=Depends(current)):
    return disconnect(u.id, device)


@router.get("/presence/health")
def health(u=Depends(current)):
    try:
        return {"redis": bool(client().ping())}
    except Exception as exc:
        raise HTTPException(503, "Redis unavailable") from exc


@router.websocket("/ws/presence")
async def events(ws: WebSocket):
    await ws.accept()
    pubsub = None
    try:
        auth = await asyncio.wait_for(ws.receive_json(), 10)
        token = auth["token"]
        uid = int(decode(token, "access")["sub"])
        def authorize():
            decode(token, "access")
            with Session() as s:
                u = s.get(User, uid)
                if not u or u.kind != "user" or u.data.get("disabled") or "self" not in permissions_for(s, uid):
                    raise HTTPException(401, "Account unavailable")
        await asyncio.to_thread(authorize)
        pubsub = client().pubsub(ignore_subscribe_messages=True)
        await asyncio.to_thread(pubsub.subscribe, f"mindspace:events:{uid}")
        previous = None
        while True:
            await asyncio.to_thread(authorize)
            snapshot = await asyncio.to_thread(status, uid)
            if snapshot != previous:
                await ws.send_json({"type": "presence", **snapshot})
                previous = snapshot
            message = await asyncio.to_thread(pubsub.get_message, timeout=0.2)
            if message:
                await ws.send_json({"type": "refresh"})
            try:
                await asyncio.wait_for(ws.receive_text(), 0.5)
            except asyncio.TimeoutError:
                pass
    except WebSocketDisconnect:
        pass
    except Exception:
        await ws.close(1008)
    finally:
        if pubsub is not None:
            await asyncio.to_thread(pubsub.close)
