"""Run separately: python -m app.workers.matching."""
from app.db.entities import User
import logging
import time
from fastapi import HTTPException
from app.db.session import Session, Record
from app.db.repository import rows, update
from app.modules.advanced import retry, now
from app.services.presence import client, publish
from datetime import datetime

log = logging.getLogger(__name__)


def tick():
    with Session() as s:
        ids = [r.id for r in rows(s, "queue") if r.data["status"] == "SEARCHING"]
    for id in ids:
        try:
            with Session() as s:
                r = s.get(Record, id)
                if not r:
                    continue
                u = s.get(User, r.owner)
                if not u or u.data.get("disabled"):
                    s.refresh(r, with_for_update=True)
                    if r.data["status"] == "SEARCHING":
                        update(r, status="CANCELLED")
                        s.commit()
                    continue
                result = retry(id, u, s)
                if result["status"] != "SEARCHING":
                    publish(u.id)
        except HTTPException:
            continue
        except Exception:
            log.exception("Queue processing failed: %s", id)


def run():
    while True:
        try:
            lock = client().lock("mindspace:matching:worker", timeout=120, blocking_timeout=0)
            if lock.acquire(blocking=False):
                try:
                    tick()
                finally:
                    lock.release()
        except Exception:
            log.exception("Matching worker unavailable")
        time.sleep(2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
