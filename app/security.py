"""Session tokens, origin checks, rate limiting, security headers, PII-safe logging."""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from .config import settings

TOKEN_TTL_S = 20 * 60


def _sign(payload: str) -> str:
    return hmac.new(settings.secret_key.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]


def make_token(claim_id: str) -> str:
    exp = int(time.time()) + TOKEN_TTL_S
    payload = f"{claim_id}.{exp}"
    raw = f"{payload}.{_sign(payload)}"
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def verify_token(token: str) -> str | None:
    """Return claim_id if the token is valid and unexpired."""
    try:
        pad = "=" * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(token + pad).decode()
        claim_id, exp, sig = raw.rsplit(".", 2)
    except Exception:
        return None
    if not hmac.compare_digest(sig, _sign(f"{claim_id}.{exp}")):
        return None
    if int(exp) < time.time():
        return None
    return claim_id


def origin_allowed(origin: str | None, host: str | None) -> bool:
    if not origin:
        return False
    o = origin.rstrip("/")
    if settings.allowed_origins:
        return o in settings.allowed_origins
    # same-origin only
    m = re.match(r"^https?://([^/]+)$", o)
    return bool(m and host and m.group(1).lower() == host.lower())


class RateLimiter:
    """Sliding window per key. In-memory (single instance deployment)."""

    def __init__(self, limit: int, window_s: float) -> None:
        self.limit, self.window = limit, window_s
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        if len(self.hits) > 10000:  # bound memory
            for k in list(self.hits)[:5000]:
                if not self.hits[k]:
                    del self.hits[k]
        return True


session_limiter = RateLimiter(limit=10, window_s=60)
api_limiter = RateLimiter(limit=60, window_s=60)
active_ws: dict[str, int] = defaultdict(int)
MAX_WS_PER_IP = 3


def client_ip(request_or_ws) -> str:
    c = request_or_ws.client
    return c.host if c else "unknown"


CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self' wss: ws:; media-src 'self' blob:; worker-src 'self' blob:; "
    "font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
)


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        resp = await call_next(request)
        h = resp.headers
        h["Content-Security-Policy"] = CSP
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=(), payment=(), usb=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        h["Cross-Origin-Resource-Policy"] = "same-origin"
        if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
            h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path.startswith("/api/"):
            h["Cache-Control"] = "no-store"
        return resp


# ---- PII-safe logging: mask anything that looks like an ID or long digit run
_ID_RX = re.compile(r"\b(?=[A-Z0-9]*\d)[A-Z0-9]{6,}\b", re.I)


def redact(s: str) -> str:
    return _ID_RX.sub(lambda m: m.group(0)[:2] + "***", s)


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact(record.msg)
        if record.args:
            record.args = tuple(redact(a) if isinstance(a, str) else a for a in record.args)
        return True
