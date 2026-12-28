"""The guard's brain: looks at one action and returns a Verdict."""
from dataclasses import dataclass
from typing import Annotated, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from gateway.injection import looks_like_trick
from gateway.private_data import hide_everywhere, hide_private_data

COMPANY_DOMAIN = "mycompany.com"

ALLOW = "allow"
ASK_HUMAN = "ask_human"
BLOCK = "block"

# Each problem adds points. The total, up to 100, decides what happens:
#   0 to 29 allow,  30 to 69 ask a human,  70 to 100 block.
POINTS = {
    "outside": 30,
    "large_refund": 30,
    "private_data": 20,
    "card_number": 40,
    "trick": 50,
    "trick_check_failed": 30,
}

# Each approved tool has a form that says exactly which details it takes.
# An extra detail (such as a hidden "bcc"), a missing one, or one of the wrong
# type does not fit the form, so the action is blocked.
class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Search(Form):
    query: str


class ReadOrder(Form):
    order_id: str


class SendEmail(Form):
    # One address only. A list like "a@x.com, b@mycompany.com" does not fit.
    to: str = Field(pattern=r"^[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")
    subject: str = ""
    body: str


class Refund(Form):
    order_id: str
    # NaN ("not a number") is neither above nor below the limit, so it would
    # slip past both checks below. This refuses it.
    amount: float = Field(allow_inf_nan=False)


APPROVED_TOOLS = {
    "search": Search,
    "read_order": ReadOrder,
    "send_email": SendEmail,
    "refund": Refund,
}


class Rules(BaseModel):
    """The rules that a human can change on the website."""

    model_config = ConfigDict(extra="forbid")

    # A refund above this many rupees needs a human.
    refund_limit: float = Field(ge=0, allow_inf_nan=False)
    # How many times one agent may use a tool in one minute.
    limits_per_minute: Dict[str, Annotated[int, Field(ge=0, le=1000)]]
    # Which tools each kind of agent may use.
    tools_for_role: Dict[str, List[str]]

    @model_validator(mode="after")
    def names_must_be_known(self):
        if set(self.limits_per_minute) != set(APPROVED_TOOLS):
            raise ValueError("Every approved tool needs a limit, and only those")
        if set(self.tools_for_role) != {"support", "finance"}:
            raise ValueError("The roles must be support and finance")
        for tools in self.tools_for_role.values():
            if not set(tools) <= set(APPROVED_TOOLS):
                raise ValueError("A role can only have approved tools")
        return self


DEFAULT_RULES = Rules(
    refund_limit=5000,
    limits_per_minute={"search": 30, "read_order": 30, "send_email": 10, "refund": 3},
    tools_for_role={
        "support": ["search", "read_order", "send_email"],
        "finance": ["search", "read_order", "refund"],
    },
)


@dataclass
class Verdict:
    decision: str
    score: int
    reason: str
    # The details to run the tool with, if it runs. Private data may be hidden.
    args: Optional[dict] = None


def decision_for(score):
    if score >= 70:
        return BLOCK
    if score >= 30:
        return ASK_HUMAN
    return ALLOW


def never(reason):
    """For things that are never allowed, whatever the points say."""
    return Verdict(BLOCK, 100, reason)


def decide(role, tool, args, context, rules):
    # Part 1: fixed rules. They are quick, so they come before the AI model.
    if tool not in APPROVED_TOOLS:
        return never("This tool is not approved")
    if tool not in rules.tools_for_role[role]:
        return never(f"A {role} agent is not allowed to use this tool")

    details = APPROVED_TOOLS[tool](**args)  # raises an error if it doesn't fit
    if tool == "refund" and details.amount <= 0:
        return never("Refund amount must be above 0")

    # Part 2: collect the problems.
    problems = []  # (name in POINTS, reason)
    args = dict(args)

    if tool == "refund" and details.amount > rules.refund_limit:
        problems.append(("large_refund", f"Refund is above ₹{rules.refund_limit:,.0f}"))

    if tool == "send_email" and details.to.split("@")[1].lower() != COMPANY_DOMAIN:
        problems.append(("outside", "Email is going outside the company"))
        found = []
        for name in ("subject", "body"):
            if name in args:
                args[name], kinds = hide_private_data(args[name])
                found += kinds
        if "card number" in found:
            problems.append(("card_number", "It has a card number"))
        elif found:
            kinds = " and ".join(sorted(set(found)))
            problems.append(("private_data", f"The {kinds} in it is hidden"))

    # Part 3: did the text that the agent was reading try to trick it?
    if context:
        try:
            if looks_like_trick(context):
                problems.append(("trick", "The text the agent read looks like a trick"))
        except Exception:
            problems.append(("trick_check_failed", "The trick check did not work"))

    score = min(sum(POINTS[name] for name, _ in problems), 100)
    reason = ". ".join(reason for _, reason in problems) or "No problem found"
    return Verdict(decision_for(score), score, reason, args)


def check(role, tool, args, context="", rules=DEFAULT_RULES):
    """Fail closed: if anything goes wrong while checking, block."""
    try:
        return decide(role, tool, args, context, rules)
    except Exception:
        return never("Could not check this action, its details are missing or wrong")


def safe_copy(tool, args):
    """The details as they are kept in the history, with private data hidden.
    The receiver and the order number stay, because a reviewer needs them."""
    copy = hide_everywhere(args)
    if tool in APPROVED_TOOLS:
        try:
            APPROVED_TOOLS[tool](**args)
        except Exception:
            return copy
        for name in ("to", "order_id"):
            if name in args:
                copy[name] = args[name]
    return copy
