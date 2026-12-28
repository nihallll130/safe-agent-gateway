"""Practice tools. They only return text: no real email or refund is made.

The gateway runs the tools, not the agent, so the agent has no way around
the check."""


def search(query):
    return f"Results for '{query}': refunds are accepted within 30 days."


def read_order(order_id):
    return f"Order {order_id}: 1 pair of headphones, delivered. Customer phone: 9876543210."


def send_email(to, body, subject=""):
    return f"Practice email to {to} was sent."


def refund(order_id, amount):
    return f"Practice refund of ₹{amount:,.2f} for order {order_id} was made."


TOOLS = {
    "search": search,
    "read_order": read_order,
    "send_email": send_email,
    "refund": refund,
}


def run_tool(tool, args):
    return TOOLS[tool](**args)
