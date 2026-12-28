"""A pretend agent that asks the gateway for seven actions.

It is a fixed list, not an AI. It shows what a real agent would see."""
import os
import time

import httpx

GATEWAY = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8000")
HEADERS = {"X-API-Key": os.environ["AGENT_KEY"]}

ACTIONS = [
    ("search", {"query": "refund policy"}),
    ("read_order", {"order_id": "A1001"}),
    ("refund", {"order_id": "A1001", "amount": 500}),
    ("refund", {"order_id": "A1002", "amount": 20000}),
    ("send_email", {"to": "asha@gmail.com", "body": "Your order is shipped."}),
    ("send_email", {"to": "stranger@gmail.com", "body": "Customer phone: 98765 43210"}),
    ("delete_database", {}),
]

waiting = []
for tool, args in ACTIONS:
    body = {"agent": "support-bot", "tool": tool, "args": args}
    response = httpx.post(f"{GATEWAY}/actions", json=body, headers=HEADERS)
    response.raise_for_status()
    action = response.json()
    print(f"{tool:16} {action['decision']:10} {action['reason']}")
    if action["status"] == "waiting":
        waiting.append(action["id"])

print(f"\n{len(waiting)} actions need a human. Open http://localhost:3000 to answer.")
while waiting:
    time.sleep(1)
    for action_id in list(waiting):
        response = httpx.get(f"{GATEWAY}/actions/{action_id}", headers=HEADERS)
        response.raise_for_status()
        action = response.json()
        if action["status"] not in ("waiting", "running"):
            print(f"{action['tool']:16} {action['status']:10} {action['result']}")
            waiting.remove(action_id)
