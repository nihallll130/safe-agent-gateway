from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

import gateway.main as main
from gateway.database import Action, Session

SUPPORT = {"X-API-Key": "test-support-key"}
FINANCE = {"X-API-Key": "test-finance-key"}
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


def ask(client, tool, args, agent=None):
    agent = agent or (FINANCE if tool == "refund" else SUPPORT)
    response = client.post("/actions", json={"tool": tool, "args": args}, headers=agent)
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
    assert client.get(f"/actions/{action['id']}", headers=FINANCE).json()["status"] == "done"


def test_rejected_action_never_runs(client, runs):
    action = ask(client, "refund", BIG_REFUND)
    url = f"/actions/{action['id']}"
    assert client.post(url + "/reject", headers=REVIEWER).json()["status"] == "rejected"
    assert client.post(url + "/approve", headers=REVIEWER).status_code == 409
    assert runs == []


def test_agent_cannot_approve_or_read_history(client, runs):
    action = ask(client, "refund", BIG_REFUND)
    assert client.post(f"/actions/{action['id']}/approve", headers=FINANCE).status_code == 401
    assert client.get("/actions", headers=FINANCE).status_code == 401
    assert runs == []


def test_no_key_is_refused(client):
    body = {"tool": "search", "args": {"query": "hi"}}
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
    body = {"tool": "search", "args": {"query": "hi"}}
    assert client.post("/actions", json=body, headers=SUPPORT).status_code == 500
    assert runs == []


def test_tool_error_is_recorded(client, monkeypatch):
    def broken_tool(tool, args):
        raise RuntimeError("no connection")

    monkeypatch.setattr(main, "run_tool", broken_tool)
    assert ask(client, "search", {"query": "hi"})["status"] == "failed"


def test_key_decides_the_role(client, runs):
    action = ask(client, "refund", {"order_id": "A1", "amount": 10}, agent=SUPPORT)
    assert (action["agent"], action["role"]) == ("support-bot", "support")
    assert action["status"] == "blocked"
    assert runs == []


def test_agent_sees_only_its_own_actions(client):
    action = ask(client, "refund", BIG_REFUND)
    assert client.get(f"/actions/{action['id']}", headers=SUPPORT).status_code == 404


def test_history_hides_private_data(client, runs):
    args = {"to": "ravi@mycompany.com", "body": "Call 9876543210"}
    action = ask(client, "send_email", args)
    assert runs == [("send_email", args)]  # a colleague gets the real number
    assert action["args"] == {"to": "ravi@mycompany.com", "body": "Call 98******10"}

    action = ask(client, "delete_customer", {"list": [{"phone": 9876543210}]})
    assert action["args"] == {"list": [{"phone": "98******10"}]}


def test_result_hides_private_data(client):
    action = ask(client, "read_order", {"order_id": "A1"})
    assert "98******10" in action["result"]


def test_approved_email_is_sent_with_data_hidden(client, runs):
    action = ask(client, "send_email", {"to": "x@gmail.com", "body": "Call 9876543210"})
    client.post(f"/actions/{action['id']}/approve", headers=REVIEWER)
    assert runs == [("send_email", {"to": "x@gmail.com", "body": "Call 98******10"})]


def test_rate_limit(client, runs):
    args = {"to": "ravi@mycompany.com", "body": "Hi"}
    with ThreadPoolExecutor(8) as pool:
        statuses = list(pool.map(lambda _: ask(client, "send_email", args)["status"], range(25)))
    assert sorted(statuses) == ["blocked"] * 15 + ["done"] * 10
    assert len(runs) == 10
    # Another tool still works, and so does the same tool a minute later.
    assert ask(client, "search", {"query": "hi"})["status"] == "done"
    with Session() as session:
        for action in session.query(Action):
            action.created_at -= timedelta(minutes=2)
        session.commit()
    assert ask(client, "send_email", args)["status"] == "done"


def test_very_long_context_is_refused(client, runs):
    body = {"tool": "search", "args": {"query": "hi"}, "context": "a" * 20001}
    assert client.post("/actions", json=body, headers=SUPPORT).status_code == 422
    assert runs == []
