"""Very small in-memory rate limiter (per client IP and action, per minute)."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def limit(request: Request, action: str, per_minute: int) -> None:
    key = (request.client.host if request.client else "local", action)
    q = _hits[key]
    now = time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= per_minute:
        raise HTTPException(429, "Too many requests — please wait a minute")
    q.append(now)
