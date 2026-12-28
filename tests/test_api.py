from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

import gateway.main as main
from gateway.database import Action, Session

AGENT = {"X-API-Key": "test-agent-key"}
REVIEWER = {"X-API-Key": "test-reviewer-key"}
BIG_REFUND = {"order_id": "A1", "amount": 20000}


@pytest.fixture
def client():
    with TestClient(main.app, raise_server_exceptions=False) as client:
        with Session() as session:
            session.execute(delete(Action))
            session.commit()
        yield client


@pytest.fixture
def runs(monkeypatch):
    """Records every tool that really runs."""
    runs = []

    def fake_run(tool, args):
        runs.append((tool, args))
        return "ok"

    monkeypatch.setattr(main, "run_tool", fake_run)
    return runs


def ask(client, tool, args):
    body = {"agent": "support-bot", "tool": tool, "args": args}
    response = client.post("/actions", json=body, headers=AGENT)
    assert response.status_code == 200
    return response.json()


def test_allowed_action_runs(client, runs):
    action = ask(client, "search", {"query": "refund policy"})
    assert (action["decision"], action["status"]) == ("allow", "done")
    assert runs == [("search", {"query": "refund policy"})]


def test_blocked_action_never_runs(client, runs):
    action = ask(client, "delete_database", {})
    assert (action["decision"], action["status"]) == ("block", "blocked")
    assert client.post(f"/actions/{action['id']}/approve", headers=REVIEWER).status_code == 409
    assert runs == []


def test_approved_action_runs_once(client, runs):
    action = ask(client, "refund", BIG_REFUND)
    assert action["status"] == "waiting"
    assert runs == []

    url = f"/actions/{action['id']}/approve"
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: client.post(url, headers=REVIEWER).status_code, range(8)))
    assert sorted(codes) == [200] + [409] * 7
    assert runs == [("refund", BIG_REFUND)]
    assert client.get(f"/actions/{action['id']}", headers=AGENT).json()["status"] == "done"


def test_rejected_action_never_runs(client, runs):
    action = ask(client, "refund", BIG_REFUND)
    url = f"/actions/{action['id']}"
    assert client.post(url + "/reject", headers=REVIEWER).json()["status"] == "rejected"
    assert client.post(url + "/approve", headers=REVIEWER).status_code == 409
    assert runs == []


def test_agent_cannot_approve_or_read_history(client, runs):
    action = ask(client, "refund", BIG_REFUND)
    assert client.post(f"/actions/{action['id']}/approve", headers=AGENT).status_code == 401
    assert client.get("/actions", headers=AGENT).status_code == 401
    assert runs == []


def test_no_key_is_refused(client):
    body = {"agent": "x", "tool": "search", "args": {"query": "hi"}}
    assert client.post("/actions", json=body).status_code == 401


def test_history_keeps_every_action(client):
    ask(client, "search", {"query": "hi"})
    ask(client, "refund", BIG_REFUND)
    ask(client, "delete_database", {})
    history = client.get("/actions", headers=REVIEWER).json()
    assert [a["decision"] for a in history] == ["block", "ask_human", "allow"]
    assert all(a["reason"] and a["created_at"] for a in history)


def test_nothing_runs_if_history_cannot_be_saved(client, runs, monkeypatch):
    def broken_session():
        raise RuntimeError("database is down")

    monkeypatch.setattr(main, "Session", broken_session)
    body = {"agent": "x", "tool": "search", "args": {"query": "hi"}}
    assert client.post("/actions", json=body, headers=AGENT).status_code == 500
    assert runs == []


def test_tool_error_is_recorded(client, monkeypatch):
    def broken_tool(tool, args):
        raise RuntimeError("no connection")

    monkeypatch.setattr(main, "run_tool", broken_tool)
    assert ask(client, "search", {"query": "hi"})["status"] == "failed"
