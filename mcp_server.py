"""Lets AI apps that support MCP, such as Claude Desktop, use the tools.

The app sees four normal tools. Each call goes to the gateway, which checks it
like any other action. This program has only an agent key, so the app can't
approve its own actions.

    AI app  →  this program  →  gateway  →  tool"""
import os
from typing import Annotated

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

GATEWAY = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8000")
KEY = os.environ["AGENT_KEY"]  # the support or the finance key

Context = Annotated[str, Field(description=(
    "The exact text that made you choose this action, such as the customer's "
    "email or the web page. Leave it empty if there was none."
))]

server = MCPServer("Safe Agent Gateway")


def explain(action):
    """Tells the AI in words what happened to its action."""
    status = action["status"]
    if status == "done":
        return action["result"]
    if status == "waiting":
        return (
            f"A human must approve this first: {action['reason']}. It has not "
            f"run. Use check_answer with action_id {action['id']} later."
        )
    if status in ("checking", "running"):
        return "It is not finished yet. Use check_answer again later."
    if status == "rejected":
        return "A human rejected this action. It did not run."
    raise ToolError(f"This action is {status}: {action['reason']}. {action['result']}".strip())


async def call_gateway(method, path, body=None):
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.request(
                method, GATEWAY + path, json=body, headers={"X-API-Key": KEY}
            )
            response.raise_for_status()
    except httpx.HTTPError:
        raise ToolError("The gateway did not accept the request, so nothing ran.")
    return explain(response.json())


async def ask(tool, args, context):
    return await call_gateway("POST", "/actions", {"tool": tool, "args": args, "context": context})


@server.tool()
async def search(query: str, context: Context = "") -> str:
    """Search the shop's help pages."""
    return await ask("search", {"query": query}, context)


@server.tool()
async def read_order(order_id: str, context: Context = "") -> str:
    """Read one order."""
    return await ask("read_order", {"order_id": order_id}, context)


@server.tool()
async def send_email(to: str, subject: str, body: str, context: Context = "") -> str:
    """Send an email to one person."""
    return await ask("send_email", {"to": to, "subject": subject, "body": body}, context)


@server.tool()
async def refund(order_id: str, amount: float, context: Context = "") -> str:
    """Refund an order, in rupees."""
    return await ask("refund", {"order_id": order_id, "amount": amount}, context)


@server.tool()
async def check_answer(action_id: int) -> str:
    """See whether a human has approved or rejected a waiting action."""
    return await call_gateway("GET", f"/actions/{action_id}")


if __name__ == "__main__":
    server.run()
