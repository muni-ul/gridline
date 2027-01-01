"""Request isolation and limits for the public single-process simulator."""

import os
import secrets
from urllib.parse import urlsplit

from nicegui import Client
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.responses import Response

COOKIE = "gridline_browser"
MAX_UPLOAD = 280_000


class HostedRequests:
    """Bind the page's transport and upload requests to the originating browser."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        req = HTTPConnection(scope)
        path = scope["path"]
        socket = scope["type"] == "websocket"

        async def reject(status=403):
            if socket:
                await send({"type": "websocket.close", "code": 1008})
            else:
                await Response(status_code=status)(scope, receive, send)

        owner = req.cookies.get(COOKIE)
        root = path == "/" and scope.get("method") == "GET"
        if root:
            req.state.owner = owner or secrets.token_urlsafe(32)
        upload = path.startswith("/_nicegui/client/") and "/upload/" in path
        transport = path.startswith("/_nicegui_ws/")
        if transport or upload:
            origin = req.headers.get("origin")
            if origin:
                try:
                    host = urlsplit(origin).netloc.lower()
                except ValueError:
                    return await reject()
                if host != req.headers.get("host", "").lower():
                    return await reject()
            key = path.split("/")[3] if upload else req.query_params.get("client_id")
            client = Client.instances.get(key)
            if not owner or not client or getattr(client.request.state, "owner", None) != owner:
                return await reject()
        if upload:
            try:
                size = int(req.headers.get("content-length", "-1"))
            except ValueError:
                return await reject(400)
            if not 0 <= size <= MAX_UPLOAD or "transfer-encoding" in req.headers:
                return await reject(413)

        async def headers(message):
            if message["type"] == "http.response.start":
                h = MutableHeaders(scope=message)
                h["X-Content-Type-Options"] = "nosniff"
                h["Referrer-Policy"] = "no-referrer"
                h["X-Frame-Options"] = "DENY"
                h["Content-Security-Policy"] = (
                    "frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
                )
                if root or upload or transport:
                    h["Cache-Control"] = "private, no-store"
                if root and not owner:
                    secure = "; Secure" if os.getenv("RENDER") or req.url.scheme == "https" else ""
                    h.append(
                        "set-cookie",
                        f"{COOKIE}={req.state.owner}; Path=/; HttpOnly; SameSite=Lax{secure}",
                    )
            await send(message)

        await self.app(scope, receive, headers)
