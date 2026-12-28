"""The public demo and attack simulator on the website. Visitors need no key.

This part only asks the guard for a decision. No tool runs and nothing is saved, so a
visitor can't change anything."""
import json
import time
from collections import deque
from threading import Lock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from gateway import simulator
from gateway.database import Session
from gateway.rules import check, safe_copy
from gateway.settings import get_rules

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


def current_rules():
    with Session() as session:
        return get_rules(session)


@router.get("/health")
def health():
    """The website calls this first, to wake up a sleeping server."""
    return {"ok": True}


@router.post("/demo")
def demo(request: DemoRequest):
    if len(json.dumps(request.args)) > 3000:
        raise HTTPException(422, "The details are too long")
    take_a_turn()
    verdict = check(request.role, request.tool, request.args, request.context, current_rules())
    return {
        "decision": verdict.decision,
        "score": verdict.score,
        "reason": verdict.reason,
        "args": verdict.args or safe_copy(request.tool, request.args),
    }


@router.get("/simulator")
def get_simulator():
    return simulator.list_tests()


@router.post("/simulator/{number}")
def run_simulator(number: int):
    """Runs one known trick. The texts are always the same, so the AI model's
    answers are remembered, and many visitors don't use up its free limit."""
    if not 0 <= number < len(simulator.TESTS):
        raise HTTPException(404, "No such test")
    return simulator.run_test(number, current_rules())
