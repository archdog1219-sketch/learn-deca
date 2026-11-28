"""Keep the local server local.

The app runs a server on this computer. Without these guards any website open in the student's browser could talk to it:
fetch requests, form posts and WebSockets carry no cross-site protection of their own, and a hostile host name can be
pointed at 127.0.0.1 (DNS rebinding). The guard below refuses, for both HTTP and WebSocket:

* a request whose ``Host`` is not a local name, and
* a request that carries an ``Origin`` which is not this computer (browsers always send one on cross-site requests and
  WebSocket handshakes). Tools such as curl send no ``Origin`` and are unaffected.
"""

from __future__ import annotations

import os
import re

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

#: Only pages served from this computer may call the API from a browser.
LOCAL_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1", "testserver"}


def is_local_origin(origin: str) -> bool:
    return re.match(LOCAL_ORIGIN_REGEX, origin) is not None


def _env_list(name: str) -> list[str]:
    return [x.strip().rstrip("/") for x in os.environ.get(name, "").replace("\n", ",").split(",") if x.strip()]


def allowed_hosts() -> list[str]:
    """Local names, plus any named in DEEPTUTOR_ALLOWED_HOSTS (comma separated) for a deliberate remote setup."""
    return [*sorted(LOCAL_HOSTS), *_env_list("DEEPTUTOR_ALLOWED_HOSTS")]


def allowed_origin(origin: str) -> bool:
    return is_local_origin(origin) or origin.rstrip("/") in _env_list("CORS_ORIGIN") + _env_list("CORS_ORIGINS")


def _host_name(host: str) -> str:
    host = host.strip().lower()
    if host.startswith("["):
        return host.split("]")[0] + "]"
    return host.split(":")[0]


class LocalOnlyGuard:
    """Pure ASGI middleware (it sees WebSocket handshakes, which ordinary HTTP middleware does not)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        host = _host_name(headers.get("host", ""))
        origin = headers.get("origin")
        bad_host = host not in set(allowed_hosts())
        bad_origin = origin is not None and not allowed_origin(origin)
        if not (bad_host or bad_origin):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            await receive()  # the connect message
            await send({"type": "websocket.close", "code": 1008})
            return
        reason = "host_not_allowed" if bad_host else "origin_not_allowed"
        await JSONResponse({"detail": reason}, status_code=403 if bad_origin else 400)(scope, receive, send)


def install_local_only(app) -> None:  # noqa: ANN001
    app.add_middleware(LocalOnlyGuard)
