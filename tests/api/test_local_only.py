"""The local server refuses other websites and hostile host names, for HTTP and for WebSockets."""

from __future__ import annotations

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from deeptutor.api.local_only import LOCAL_ORIGIN_REGEX, allowed_hosts, allowed_origin, install_local_only, is_local_origin


def make():
    app = FastAPI()

    @app.get("/secret")
    def secret():
        return {"chats": ["private"]}

    @app.post("/act")
    def act():
        return {"done": True}

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        await socket.accept()
        await socket.send_json({"hello": "agent"})
        await socket.close()

    install_local_only(app)
    app.add_middleware(CORSMiddleware, allow_origin_regex=LOCAL_ORIGIN_REGEX, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    return TestClient(app, base_url="http://localhost:18801")


def test_only_this_computer_counts_as_a_local_origin():
    for ok in ("http://localhost:18802", "http://127.0.0.1:18802", "http://localhost", "https://localhost:3000", "http://[::1]:5173"):
        assert is_local_origin(ok), ok
    for bad in ("https://evil.example", "http://localhost.evil.example", "http://127.0.0.1.evil.example", "http://evil.example:18802/localhost",
                "http://192.168.1.5:18802", "null", ""):
        assert not is_local_origin(bad), bad


def test_a_page_from_another_website_cannot_read_or_act():
    c = make()
    assert c.get("/secret", headers={"Origin": "https://evil.example"}).status_code == 403
    r = c.post("/act", headers={"Origin": "https://evil.example", "Content-Type": "text/plain"}, content="x")   # a form-style post
    assert r.status_code == 403
    assert c.get("/secret", headers={"Origin": "null"}).status_code == 403                                      # sandboxed pages send "null"


def test_the_app_itself_and_tools_without_an_origin_are_allowed():
    c = make()
    r = c.get("/secret", headers={"Origin": "http://127.0.0.1:18802"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://127.0.0.1:18802"
    assert c.get("/secret").status_code == 200                                                                  # curl, the app's own shell
    assert c.post("/act").json() == {"done": True}


def test_a_hostile_host_name_pointing_at_this_computer_is_refused():
    assert make().get("/secret", headers={"Host": "attacker.example:18801"}).status_code == 400


def test_a_website_cannot_open_the_websocket_but_the_app_can():
    c = make()
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/ws", headers={"Origin": "https://evil.example"}) as ws:
            ws.receive_json()
    with c.websocket_connect("/ws", headers={"Origin": "http://localhost:18802"}) as ws:
        assert ws.receive_json() == {"hello": "agent"}
    with c.websocket_connect("/ws") as ws:                                                                      # no Origin: not a browser
        assert ws.receive_json() == {"hello": "agent"}


def test_a_websocket_to_a_hostile_host_is_refused():
    with pytest.raises(WebSocketDisconnect):
        with make().websocket_connect("/ws", headers={"Host": "attacker.example"}) as ws:
            ws.receive_json()


def test_extra_hosts_and_origins_can_be_added_on_purpose(monkeypatch):
    monkeypatch.setenv("DEEPTUTOR_ALLOWED_HOSTS", "study.lan, tutor.home")
    monkeypatch.setenv("CORS_ORIGIN", "https://tutor.home/")
    assert "study.lan" in allowed_hosts() and "localhost" in allowed_hosts()
    assert allowed_origin("https://tutor.home") and not allowed_origin("https://evil.example")
