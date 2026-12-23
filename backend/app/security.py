"""Process-local limits for the loopback demo; use shared edge limits in production."""
from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class RateLimit:
    def __init__(self, allowed: int, window_seconds: int, max_keys: int = 4096):
        self.allowed = allowed
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self.events: OrderedDict[str, deque[float]] = OrderedDict()
        self.lock = Lock()

    def check(self, key):
        with self.lock:
            now = monotonic()
            if key not in self.events and len(self.events) >= self.max_keys:
                _, oldest = next(iter(self.events.items()))
                if oldest[-1] > now - self.window_seconds:
                    raise HTTPException(429, 'Too many requests. Try again shortly.', headers={'Retry-After': str(self.window_seconds)})
                self.events.popitem(last=False)
            hits = self.events.setdefault(key, deque())
            while hits and hits[0] <= now - self.window_seconds:
                hits.popleft()
            if len(hits) >= self.allowed:
                delay = max(1, ceil(hits[0] + self.window_seconds - now))
                raise HTTPException(429, 'Too many requests. Try again shortly.', headers={'Retry-After': str(delay)})
            hits.append(now)
            self.events.move_to_end(key)


API_HEADERS = {
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
}
