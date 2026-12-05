import os
from functools import lru_cache
from datetime import datetime, timezone
from fastapi import HTTPException


@lru_cache(maxsize=1)
def client():
    import redis
    return redis.Redis.from_url(os.environ['REDIS_URL'], socket_timeout=2, socket_connect_timeout=2, decode_responses=True)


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
