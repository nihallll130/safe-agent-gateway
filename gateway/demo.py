"""The public demo on the website. Visitors need no key.

It only asks the guard for a decision. No tool runs and nothing is saved, so a
visitor can't change anything."""
import json
import time
from collections import deque
from threading import Lock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from gateway.rules import check, safe_copy

# For all visitors together, so that nobody can flood the AI model. If its free
# limit for the day is used up, the trick check fails and a human must decide.
MAX_PER_MINUTE = 20

router = APIRouter()
recent = deque()  # the times of the checks in the last minute
counting = Lock()


class DemoRequest(BaseModel):
    role: str
    tool: str = Field(max_length=100)
    args: dict
    context: str = Field("", max_length=1500)


def take_a_turn():
    with counting:
        now = time.monotonic()
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= MAX_PER_MINUTE:
            raise HTTPException(429, "The demo is busy. Please try again later.")
        recent.append(now)


@router.get("/health")
def health():
    """The website calls this first, to wake up a sleeping server."""
    return {"ok": True}


@router.post("/demo")
def demo(request: DemoRequest):
    if len(json.dumps(request.args)) > 3000:
        raise HTTPException(422, "The details are too long")
    take_a_turn()
    verdict = check(request.role, request.tool, request.args, request.context)
    return {
        "decision": verdict.decision,
        "score": verdict.score,
        "reason": verdict.reason,
        "args": verdict.args or safe_copy(request.tool, request.args),
    }
