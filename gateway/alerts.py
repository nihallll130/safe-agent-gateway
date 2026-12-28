"""Sends a message to the team when something serious is blocked.

Set ALERT_WEBHOOK_URL in .env to a Slack "incoming webhook" address. For
Discord, use its webhook address with /slack added at the end."""
import os
import time

import httpx

from gateway.database import Action, Session
from gateway.private_data import hide_private_data

WEBHOOK_URL = os.environ.get("ALERT_WEBHOOK_URL", "")
SERIOUS = 80  # the risk score that is high enough for an alert
QUIET_SECONDS = 300

last_sent = {}  # (agent, reason) -> time


def needs_alert(agent, reason, score):
    """Only serious cases, and the same problem at most once in 5 minutes.
    With too many messages, people stop reading them."""
    if not WEBHOOK_URL or score < SERIOUS:
        return False
    key = (agent, reason)
    if time.monotonic() - last_sent.get(key, float("-inf")) < QUIET_SECONDS:
        return False
    last_sent[key] = time.monotonic()
    return True


def alert_text(agent, tool, reason, score):
    """Says what happened, but leaves out the details, because an alert must
    not leak what the gateway has just blocked."""
    text = f"Blocked {agent}: {tool[:50]}. Risk {score} of 100. {reason}"
    text = hide_private_data(text)[0]
    # In Slack, <...> can make links and call the whole team, so switch it off.
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def send_alert(action_id, text):
    """Runs after the agent has its answer, so a slow Slack delays nobody."""
    try:
        httpx.post(WEBHOOK_URL, json={"text": text}, timeout=10).raise_for_status()
        outcome = "sent"
    except Exception:
        outcome = "failed"
    with Session() as session:
        session.get(Action, action_id).alert = outcome
        session.commit()
