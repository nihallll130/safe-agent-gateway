"""Finds out who is calling, from the secret key they send."""
import os
import secrets

from fastapi import Header, HTTPException

# Every agent has its own key, and the key decides its role. An agent can't
# just say "I am a finance agent". If a key is missing, the gateway won't start.
AGENTS = {
    os.environ["SUPPORT_AGENT_KEY"]: ("support-bot", "support"),
    os.environ["FINANCE_AGENT_KEY"]: ("finance-bot", "finance"),
}
# Only this key can approve, change rules or stop the agents. An agent never
# has it, so an agent can't approve its own actions.
REVIEWER_KEY = os.environ["REVIEWER_KEY"]
if len({*AGENTS, REVIEWER_KEY, ""}) != 4:
    raise RuntimeError("The three keys must be set, and must all be different")


def key_matches(given, expected):
    return secrets.compare_digest(given.encode(), expected.encode())


def current_agent(x_api_key: str = Header("")):
    """Returns the name and role of the agent that is calling."""
    for key, agent in AGENTS.items():
        if key_matches(x_api_key, key):
            return agent
    raise HTTPException(401, "Wrong agent key")


def reviewer_only(x_api_key: str = Header("")):
    if not key_matches(x_api_key, REVIEWER_KEY):
        raise HTTPException(401, "Wrong reviewer key")
