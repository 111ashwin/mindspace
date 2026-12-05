import os
from functools import lru_cache
from datetime import datetime, timezone
from fastapi import HTTPException


@lru_cache(maxsize=1)
def client():
    import redis
    return redis.Redis.from_url(os.environ['REDIS_URL'], socket_timeout=2, socket_connect_timeout=2, decode_responses=True, max_connections=50)


def heartbeat(user_id, device):
    try:
        r = client()
        now = datetime.now(timezone.utc).timestamp()
        key = f'mindspace:devices:{user_id}'
        with r.pipeline() as p:
            p.zadd(key, {device: now + 60})
            p.zremrangebyscore(key, '-inf', now)
            p.expire(key, 120)
            p.set(f'mindspace:lastseen:{user_id}', str(now), ex=86400 * 30)
            p.execute()
        publish(user_id)
        return {'online': True, 'ttl_seconds': 60}
    except Exception as exc:
        raise HTTPException(503, 'Presence unavailable') from exc


def status(user_id):
    try:
        r = client()
        now = datetime.now(timezone.utc).timestamp()
        count = r.zcount(f'mindspace:devices:{user_id}', f'({now}', '+inf')
        last = r.get(f'mindspace:lastseen:{user_id}')
        return {'online': bool(count), 'devices': count, 'last_seen': datetime.fromtimestamp(float(last), timezone.utc).isoformat() if last else None}
    except Exception as exc:
        raise HTTPException(503, 'Presence unavailable') from exc


def publish(user_id):
    client().publish(f"mindspace:events:{user_id}", "refresh")


def disconnect(user_id, device):
    try:
        r = client()
        r.zrem(f"mindspace:devices:{user_id}", device)
        publish(user_id)
        return status(user_id)
    except Exception as exc:
        raise HTTPException(503, "Presence unavailable") from exc
