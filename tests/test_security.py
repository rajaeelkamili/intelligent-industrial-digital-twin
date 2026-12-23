import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import app
from backend.security import Access, load_keys

KEYS = {"viewer": "key-of-the-viewer", "engineer": "key-of-the-engineer", "admin": "key-of-the-admin"}


def call(client, method, path, role=None, **headers):
    if role:
        headers["X-API-Key"] = KEYS[role]
    return client.request(method, path, headers=headers).status_code


def test_without_a_key_only_this_computer_is_answered(client):
    assert call(client, "GET", "/api/snapshot") == 200
    other_machine = TestClient(app, base_url="http://localhost", client=("192.168.1.20", 50000))
    assert call(other_machine, "GET", "/api/snapshot") == 403
    assert call(other_machine, "GET", "/api/health") == 200
    # a web page that points its own domain name at this computer
    rebound = TestClient(app, base_url="http://attacker.example", client=("127.0.0.1", 50000))
    assert call(rebound, "GET", "/api/snapshot") == 403


def test_a_role_comes_from_a_key_and_cannot_be_claimed(client, access):
    access.keys = KEYS
    assert call(client, "GET", "/api/snapshot") == 401
    assert call(client, "GET", "/api/health-index") == 401  # used to slip through with /api/health
    assert client.get("/api/snapshot", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/snapshot", headers={"X-API-Key": "é".encode()}).status_code == 401
    assert client.post("/api/reset", headers={"X-Role": "admin"}).status_code == 401
    assert client.post("/api/reset", headers={"X-Role": "admin", "X-API-Key": KEYS["viewer"]}).status_code == 403


@pytest.mark.parametrize("role,read,simulate,reset", [
    ("viewer", 200, 403, 403), ("engineer", 200, 200, 403), ("admin", 200, 200, 200),
])
def test_permissions(client, access, role, read, simulate, reset):
    access.keys = KEYS
    assert call(client, "GET", "/api/snapshot", role) == read
    assert call(client, "POST", "/api/scenarios/overheat/run", role) == simulate
    assert call(client, "POST", "/api/stops/suggest", role) == simulate
    assert call(client, "POST", "/api/reset", role) == reset


def test_browser_session_opens_the_api_and_the_live_feed(client, access):
    access.keys = KEYS
    browser = TestClient(app, base_url="http://localhost")
    with pytest.raises(WebSocketDisconnect), browser.websocket_connect("ws://localhost/ws"):
        pass
    assert browser.post("/api/session", json={"key": "wrong"}).status_code == 401
    response = browser.post("/api/session", json={"key": KEYS["viewer"]})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert KEYS["viewer"] not in cookie
    assert browser.get("/api/security/status").json() == {"api_key_enabled": True, "role": "viewer"}
    with browser.websocket_connect("ws://localhost/ws") as ws:
        assert ws.receive_json()["type"] == "snapshot"


def test_another_site_cannot_act_or_listen(client):
    evil = {"Origin": "https://evil.example"}
    assert client.post("/api/reset", headers=evil).status_code == 403
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("ws://localhost/ws", headers=evil):
        pass
    with client.websocket_connect("ws://localhost/ws") as ws:
        assert ws.receive_json()["type"] == "snapshot"
    assert client.post("/api/scenarios/overheat/run", headers={"Origin": "http://localhost"}).status_code == 200
    assert "access-control-allow-origin" not in client.get("/api/snapshot", headers=evil).headers


def test_no_endpoint_opens_a_file_chosen_by_the_caller(client):
    assert client.get("/api/datasets/load?path=requirements.txt").status_code == 404
    assert client.get("/api/evaluation/cmapss/run?path=requirements.txt").status_code == 404
    # the parameter is ignored: the committed recordings are always scored
    assert client.get("/api/benchmarks/cwru?path=requirements.txt").json()["recordings"]["faulty"] == 36


@pytest.mark.parametrize("path", ["/api/audit/log?actor=a&action=b&target=c", "/api/model-registry/register?name=a&version=b"])
def test_nobody_writes_history_by_hand(client, path):
    assert client.post(path).status_code in (404, 405)


@pytest.mark.parametrize("body", ['{"temperature_delta": NaN}', '{"temperature_delta": 1e9}', '{"equipment_id": 3}'])
def test_absurd_simulations_are_refused(client, body):
    r = client.post("/api/simulate", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_unknown_names_are_reported(client):
    assert client.get("/api/history/Pump-Z").status_code == 404
    assert client.post("/api/scenarios/nope/run").status_code == 404
    assert client.post("/api/simulate", json={"equipment_id": "Pump-Z"}).status_code == 404


def test_keys_are_read_from_the_environment():
    assert load_keys({"NEXUS_API_KEY": " a ", "NEXUS_VIEWER_KEY": ""}) == {"admin": "a"}
    with pytest.raises(ValueError):
        load_keys({"NEXUS_API_KEY": "same", "NEXUS_VIEWER_KEY": "same"})


def test_sessions_expire(monkeypatch):
    access = Access(KEYS)
    token = access.open_session("viewer")

    class Connection:
        headers, cookies = {}, {"nexus_session": token}

    assert access.role(Connection) == "viewer"
    access.sessions[token] = ("viewer", 0)
    assert access.role(Connection) is None
