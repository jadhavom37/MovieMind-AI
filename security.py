"""HTTP protections: security headers, a request size limit, and rate limiting."""

from __future__ import annotations

import ipaddress
import logging
import os
import time
from collections import OrderedDict

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY = 32 * 1024
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src https://fonts.gstatic.com",
        "img-src 'self' data: https://image.tmdb.org",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)
HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def client_address(scope, trusted_proxies: int) -> str:
    """The visitor's address. Only the entries added by our own proxies are believed."""
    peer = scope["client"][0] if scope.get("client") else "unknown"
    if trusted_proxies:
        values = [value.decode("latin-1") for name, value in scope["headers"] if name == b"x-forwarded-for"]
        hops = [hop.strip() for hop in ",".join(values).split(",") if hop.strip()]
        if len(hops) >= trusted_proxies:
            return hops[-trusted_proxies]
    return peer


def rate_key(address: str) -> str:
    """One limit per IPv4 address, or per IPv6 /64, the block one home connection usually gets."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address[:64]
    return str(ipaddress.ip_network((ip, 64), strict=False)) if ip.version == 6 else str(ip)


class RateLimiter:
    """A token bucket per visitor, with a cap on how many visitors are remembered."""

    def __init__(self, per_second: float, burst: int, remember: int = 10_000):
        self.per_second, self.burst, self.remember = per_second, burst, remember
        self.buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()

    def allow(self, visitor: str) -> bool:
        now = time.monotonic()
        tokens, then = self.buckets.pop(visitor, (float(self.burst), now))
        tokens = min(self.burst, tokens + (now - then) * self.per_second)
        allowed = tokens >= 1
        self.buckets[visitor] = (tokens - 1 if allowed else tokens, now)
        if len(self.buckets) > self.remember:
            self.buckets.popitem(last=False)
        return allowed


class SecurityMiddleware:
    def __init__(self, app, per_second: float = 15, burst: int = 120):
        self.app = app
        self.limiter = RateLimiter(per_second, burst)
        self.trusted_proxies = int(os.getenv("TRUSTED_PROXIES", "0"))
        self.https = os.getenv("HTTPS_ONLY", "") == "1"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def send_with_headers(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                for name, value in HEADERS.items():
                    headers[name] = value
                if self.https:
                    headers["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        async def refuse(status: int, text: str, headers=None):
            await JSONResponse({"error": text}, status, headers)(scope, receive, send_with_headers)

        if scope["path"].startswith("/api/"):
            if not self.limiter.allow(rate_key(client_address(scope, self.trusted_proxies))):
                await refuse(429, "Too many requests. Wait a moment and try again.", {"Retry-After": "5"})
                return
            if scope["method"] == "POST":
                # Read the body here, so a missing or false Content-Length can't get around the limit.
                body = b""
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    body += message.get("body", b"")
                    if len(body) > MAX_BODY:
                        await refuse(413, "That request is too large", {"Connection": "close"})
                        return
                    if not message.get("more_body"):
                        break
                original, sent = receive, False

                async def receive():
                    nonlocal sent
                    if sent:
                        return await original()
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:
            logging.getLogger("moviemind").exception("Unhandled error")
            if started:
                raise
            await refuse(500, "Something went wrong on the server")
