"""The guard's brain: looks at one action and returns (decision, reason)."""
from pydantic import BaseModel, ConfigDict, Field

from gateway.private_data import find_private_data

COMPANY_DOMAIN = "mycompany.com"
REFUND_LIMIT = 5000

ALLOW = "allow"
ASK_HUMAN = "ask_human"
BLOCK = "block"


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


def decide(tool, args):
    if tool not in APPROVED_TOOLS:
        return BLOCK, "This tool is not approved"

    details = APPROVED_TOOLS[tool](**args)  # raises an error if it doesn't fit

    if tool == "refund":
        if details.amount <= 0:
            return BLOCK, "Refund amount must be above 0"
        if details.amount > REFUND_LIMIT:
            return ASK_HUMAN, f"Refund is above ₹{REFUND_LIMIT:,}"

    if tool == "send_email":
        domain = details.to.split("@")[1].lower()
        if domain != COMPANY_DOMAIN:
            found = find_private_data(details.subject + "\n" + details.body)
            if found:
                return BLOCK, "Private data is leaving the company: " + ", ".join(found)
            return ASK_HUMAN, "Email is going outside the company"

    return ALLOW, "Low risk"


def check(tool, args):
    """Fail closed: if anything goes wrong while checking, block."""
    try:
        return decide(tool, args)
    except Exception:
        return BLOCK, "Could not check this action, its details are missing or wrong"
