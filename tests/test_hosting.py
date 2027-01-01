"""Server-side browser and upload policy with synthetic page owners."""

from types import SimpleNamespace

from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient

from gridline import hosting


def test_page_policy(monkeypatch):
    async def sample(scope, receive, send):
        await PlainTextResponse("ok")(scope, receive, send)

    owner = "visitor"
    request = SimpleNamespace(state=SimpleNamespace(owner=owner))
    monkeypatch.setattr(
        hosting, "Client", SimpleNamespace(instances={"page": SimpleNamespace(request=request)})
    )
    monkeypatch.setenv("RENDER", "true")
    client = TestClient(hosting.HostedRequests(sample), base_url="https://dashboard.example")
    response = client.get("/")
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert response.headers["cache-control"] == "private, no-store"
    path = "/_nicegui/client/page/upload/1"
    assert client.post(path, content=b"small").status_code == 403
    client.cookies.clear()
    client.cookies.set(hosting.COOKIE, owner)
    assert client.post(path, content=b"small").status_code == 200
    assert client.post(path, content=bytes(hosting.MAX_UPLOAD + 1)).status_code == 413
    assert client.post(path, headers={"origin": "https://other.example"}).status_code == 403
    assert client.get("/_nicegui_ws/socket.io/?client_id=page").status_code == 200
    assert client.get("/_nicegui_ws/socket.io/?client_id=missing").status_code == 403
