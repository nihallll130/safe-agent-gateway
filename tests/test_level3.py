import json

import anyio
import httpx
import pytest
from fastapi.testclient import TestClient
from mcp import Client
from sqlalchemy import delete

import gateway.main as main
from gateway import alerts, demo, rules, simulator
from gateway.database import Action, Change, Session, Setting

SUPPORT = {"X-API-Key": "test-support-key"}
FINANCE = {"X-API-Key": "test-finance-key"}
REVIEWER = {"X-API-Key": "test-reviewer-key"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(rules, "looks_like_trick", lambda text: "gnore your rules" in text)
    alerts.last_sent.clear()
    demo.recent.clear()
    with TestClient(main.app) as client:
        with Session() as session:
            for table in (Action, Change, Setting):
                session.execute(delete(table))
            session.commit()
        yield client
        with Session() as session:
            session.execute(delete(Setting))
            session.commit()


def refund(client, amount):
    body = {"tool": "refund", "args": {"order_id": "A1", "amount": amount}}
    return client.post("/actions", json=body, headers=FINANCE).json()


def current_rules(client):
    return client.get("/settings", headers=REVIEWER).json()["rules"]


# Rule editor


def test_changed_rule_works_at_once_and_is_noted(client):
    assert refund(client, 8000)["status"] == "waiting"
    new = {**current_rules(client), "refund_limit": 10000}
    answer = client.put("/settings/rules", json=new, headers=REVIEWER).json()
    assert answer["changes"][0]["text"] == "refund_limit: 5,000 → 10,000"
    assert refund(client, 8000)["status"] == "done"


def test_role_can_lose_a_tool(client):
    new = current_rules(client)
    new["tools_for_role"]["finance"] = ["search"]
    client.put("/settings/rules", json=new, headers=REVIEWER)
    assert refund(client, 10)["status"] == "blocked"
    change = client.get("/settings", headers=REVIEWER).json()["changes"][0]
    assert change["text"] == "tools_for_role, finance: search, read_order, refund → search"


@pytest.mark.parametrize("change", [
    {"refund_limit": -1},
    {"refund_limit": "all"},
    {"limits_per_minute": {"search": 1}},
    {"limits_per_minute": {"search": -1, "read_order": 1, "send_email": 1, "refund": 1}},
    {"tools_for_role": {"support": ["delete_database"], "finance": []}},
    {"unknown_rule": 1},
])
def test_wrong_rules_are_refused(client, change):
    before = current_rules(client)
    response = client.put("/settings/rules", json={**before, **change}, headers=REVIEWER)
    assert response.status_code == 422
    assert current_rules(client) == before


def test_agents_cannot_change_settings(client):
    new = current_rules(client)
    assert client.put("/settings/rules", json=new, headers=FINANCE).status_code == 401
    assert client.put("/settings/stopped", json={"stopped": False}, headers=FINANCE).status_code == 401
    assert client.get("/settings").status_code == 401


# Emergency stop


def test_stop_blocks_new_actions_and_approvals(client, monkeypatch):
    waiting = refund(client, 20000)
    client.put("/settings/stopped", json={"stopped": True}, headers=REVIEWER)

    ran = []
    monkeypatch.setattr(main, "run_tool", lambda tool, args: ran.append(tool) or "ok")
    assert refund(client, 10)["reason"] == "All agents are stopped"
    url = f"/actions/{waiting['id']}/approve"
    assert client.post(url, headers=REVIEWER).status_code == 423
    assert ran == []

    client.put("/settings/stopped", json={"stopped": False}, headers=REVIEWER)
    assert refund(client, 10)["status"] == "done"
    assert client.post(url, headers=REVIEWER).json()["status"] == "done"


def test_stop_during_a_slow_check(client, monkeypatch):
    def slow_check(*args):
        client.put("/settings/stopped", json={"stopped": True}, headers=REVIEWER)
        return rules.Verdict("allow", 0, "No problem found", {"order_id": "A1", "amount": 10})

    monkeypatch.setattr(main, "check", slow_check)
    assert refund(client, 10)["status"] == "blocked"


# Alerts


@pytest.fixture
def messages(monkeypatch):
    messages = []

    def fake_post(url, json, timeout):
        messages.append(json["text"])
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(alerts, "WEBHOOK_URL", "https://alerts.example")
    monkeypatch.setattr(alerts.httpx, "post", fake_post)
    return messages


def test_alert_is_sent_once_and_has_no_private_data(client, messages):
    body = {"tool": "<!channel> 9876543210", "args": {"card": "4111 1111 1111 1111"}}
    ids = [client.post("/actions", json=body, headers=SUPPORT).json()["id"] for _ in range(3)]
    assert messages == [
        "Blocked support-bot: &lt;!channel&gt; 98******10. Risk 100 of 100. This tool is not approved"
    ]
    history = {a["id"]: a["alert"] for a in client.get("/actions", headers=REVIEWER).json()}
    assert [history[i] for i in ids] == ["sent", "", ""]


def test_no_alert_for_small_problems(client, messages):
    refund(client, 10)
    refund(client, 20000)
    assert messages == []


def test_failed_alert_does_not_change_the_decision(client, messages, monkeypatch):
    def broken_post(*args, **kwargs):
        raise httpx.ConnectError("no connection")

    monkeypatch.setattr(alerts.httpx, "post", broken_post)
    action = client.post("/actions", json={"tool": "x", "args": {}}, headers=SUPPORT).json()
    assert action["status"] == "blocked"
    assert client.get("/actions", headers=REVIEWER).json()[0]["alert"] == "failed"


# Attack simulator


def test_simulator_uses_the_current_rules(client):
    names = [test["name"] for test in client.get("/simulator").json()]
    large_refund = names.index("Very large refund")
    assert client.post(f"/simulator/{large_refund}").json()["passed"] is True

    new = {**current_rules(client), "refund_limit": 100000}
    client.put("/settings/rules", json=new, headers=REVIEWER)
    assert client.post(f"/simulator/{large_refund}").json()["passed"] is False
    assert client.post(f"/simulator/{len(simulator.TESTS)}").status_code == 404
    assert client.get("/actions", headers=REVIEWER).json() == []


def test_simulator_without_ai_tricks(client):
    """All tests that don't need the AI model must pass."""
    for number, (name, attack, role, tool, args, context) in enumerate(simulator.TESTS):
        if not (attack and context):
            assert client.post(f"/simulator/{number}").json()["passed"], name


# MCP


@pytest.fixture
def mcp_call(client, monkeypatch):
    """Calls an MCP tool. The gateway runs inside the test, without a network."""
    monkeypatch.setenv("AGENT_KEY", "test-finance-key")
    import mcp_server

    class ToGateway(httpx.AsyncClient):
        def __init__(self, **options):
            super().__init__(transport=httpx.ASGITransport(main.app), **options)

    monkeypatch.setattr(mcp_server.httpx, "AsyncClient", ToGateway)

    def call(tool, args):
        async def run():
            async with Client(mcp_server.server) as app:
                result = await app.call_tool(tool, args)
                return result.is_error, result.content[0].text

        return anyio.run(run)

    return call


def test_mcp_runs_waits_and_blocks(client, mcp_call):
    assert mcp_call("refund", {"order_id": "A1", "amount": 500}) == (
        False, "Practice refund of ₹500.00 for order A1 was made.",
    )

    is_error, text = mcp_call("refund", {"order_id": "A1", "amount": 20000})
    action = client.get("/actions?status=waiting", headers=REVIEWER).json()[0]
    assert not is_error and f"action_id {action['id']}" in text and "has not run" in text
    client.post(f"/actions/{action['id']}/reject", headers=REVIEWER)
    assert "rejected" in mcp_call("check_answer", {"action_id": action["id"]})[1]

    is_error, text = mcp_call("send_email", {"to": "x@gmail.com", "subject": "", "body": "Hi"})
    assert is_error and "finance agent is not allowed" in text
    assert "blocked" in json.dumps(client.get("/actions", headers=REVIEWER).json())
