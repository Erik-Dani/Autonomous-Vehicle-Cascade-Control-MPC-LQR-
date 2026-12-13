"""
Request context shared by the API and the web pages: language, owner and security.

``WebMiddleware`` wraps the whole application and, for every request:

* **Language** (Spanish by default, English with ``?lang=en``): the choice is kept in
  the ``lang`` cookie and exposed with :func:`lang`; the ``<html lang>`` attribute of
  every page is set accordingly (screen readers use it).
* **Owner**: each browser gets an anonymous random identifier in the ``owner``
  cookie (no account, no personal data). Experiments store a hash of it, so a visitor
  can delete only their own experiments. Programs that use the API without cookies
  receive an ``owner_token`` when they create an experiment and send it back in the
  ``X-Owner-Token`` header. :func:`owner` returns the identifier of the request.
* **Security**: requests that change data (POST, PUT, PATCH, DELETE) sent by a web
  page of *another* site are rejected (protection against cross-site request
  forgery, e.g. a page that silently deletes the history), and every response gets
  the usual protective headers (content security policy, no framing, no sniffing).
"""

import contextvars
import hashlib
import hmac
import re
import secrets
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlsplit

from app import settings

LANGS = ("es", "en")
_lang = contextvars.ContextVar("lang", default="es")
_owner = contextvars.ContextVar("owner", default="")
_admin = contextvars.ContextVar("admin", default=False)

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
CSP = ("default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; "
       "form-action 'self'; frame-ancestors 'none'")
SECURITY_HEADERS = [(b"content-security-policy", CSP.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"same-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()")]
YEAR = 60 * 60 * 24 * 365


def lang():
    """Language of the current request: "es" or "en"."""
    return _lang.get()


def owner():
    """Anonymous identifier of whoever makes the current request ("" if unknown)."""
    return _owner.get()


def is_admin():
    """True for the computer that runs the platform (or a valid PLATFORM_ADMIN_TOKEN):
    it may delete any experiment, as before experiments had an owner."""
    return _admin.get()


def owner_hash(token):
    """What an experiment stores: a hash, so the status files never contain the cookie."""
    return hashlib.sha256(token.encode()).hexdigest()[:32] if token else ""


def owns(status):
    """True if the current request may delete this experiment."""
    if is_admin():
        return True
    stored = status.get("owner") or ""
    return bool(stored) and hmac.compare_digest(stored, owner_hash(owner()))


def set_context(lang_code="es", owner_token="", admin=False):
    """For tests and scripts: set the request context by hand."""
    _lang.set(lang_code if lang_code in LANGS else "es")
    _owner.set(owner_token)
    _admin.set(admin)


def _local(scope, headers):
    """Request made on the computer that runs the server (not through a proxy)."""
    client = scope.get("client") or ("", 0)
    forwarded = any(k in headers for k in (b"x-forwarded-for", b"forwarded", b"x-real-ip"))
    return client[0] in LOCAL_HOSTS and not forwarded


def _cross_site(headers):
    """True if a browser sent this request from a page of another site."""
    site = headers.get(b"sec-fetch-site", b"").decode()
    if site == "cross-site":
        return True
    origin = headers.get(b"origin", b"").decode()
    if origin and origin != "null":
        host = headers.get(b"host", b"").decode()
        return urlsplit(origin).netloc != host
    return origin == "null"


class WebMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        cookies = SimpleCookie()
        try:
            cookies.load(headers.get(b"cookie", b"").decode("latin-1"))
        except Exception:                                  # malformed cookie header: ignore it
            cookies = SimpleCookie()

        if scope["method"] in UNSAFE and _cross_site(headers):
            body = b"Request blocked: it was sent by a page of another site."
            await send({"type": "http.response.start", "status": 403,
                        "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                    (b"content-length", str(len(body)).encode())]})
            return await send({"type": "http.response.body", "body": body})

        query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
        asked = (query.get("lang") or [""])[0]
        code = asked if asked in LANGS else (cookies["lang"].value if "lang" in cookies else "es")
        code = code if code in LANGS else "es"

        token = headers.get(b"x-owner-token", b"").decode("latin-1").strip()
        new_cookie = None
        if not token:
            token = cookies["owner"].value if "owner" in cookies else ""
        if not re.fullmatch(r"[0-9a-f]{32}", token or ""):
            token = secrets.token_hex(16)
            new_cookie = token
        admin_token = headers.get(b"x-admin-token", b"").decode("latin-1")
        admin = _local(scope, headers) or bool(settings.ADMIN_TOKEN and
                                               hmac.compare_digest(admin_token, settings.ADMIN_TOKEN))
        _lang.set(code)
        _owner.set(token)
        _admin.set(admin)

        set_cookies = []
        if new_cookie and b"x-owner-token" not in headers:
            set_cookies.append(f"owner={new_cookie}; Path=/; Max-Age={YEAR}; HttpOnly; SameSite=Lax")
        if asked in LANGS:
            set_cookies.append(f"lang={asked}; Path=/; Max-Age={YEAR}; SameSite=Lax")
        docs = scope["path"] in ("/docs", "/openapi.json")
        state = {"html": False, "start": None, "chunks": []}

        async def wrapped_send(message):
            if message["type"] == "http.response.start":
                hdrs = [(k, v) for k, v in message.get("headers", [])
                        if k.lower() not in {h for h, _ in SECURITY_HEADERS}]
                hdrs += SECURITY_HEADERS if not docs else SECURITY_HEADERS[1:]
                hdrs += [(b"set-cookie", c.encode()) for c in set_cookies]
                ctype = dict((k.lower(), v) for k, v in hdrs).get(b"content-type", b"")
                message = {**message, "headers": hdrs}
                if ctype.startswith(b"text/html"):
                    state["html"], state["start"] = True, message
                    return
                return await send(message)
            if message["type"] == "http.response.body" and state["html"]:
                state["chunks"].append(message.get("body", b""))
                if message.get("more_body"):
                    return
                body = b"".join(state["chunks"])
                body = re.sub(rb"<html(?![^>]*\blang=)", f'<html lang="{code}"'.encode(), body, count=1)
                start = state["start"]
                start["headers"] = [(k, v) for k, v in start["headers"] if k.lower() != b"content-length"]
                start["headers"].append((b"content-length", str(len(body)).encode()))
                await send(start)
                return await send({"type": "http.response.body", "body": body})
            return await send(message)

        return await self.app(scope, receive, wrapped_send)
