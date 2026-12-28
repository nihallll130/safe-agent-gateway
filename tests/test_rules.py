import pytest

from gateway.rules import check


def email(body, to="x@gmail.com", **more):
    return {"to": to, "body": body, **more}


def refund(amount):
    return {"order_id": "A1", "amount": amount}


CASES = [
    # Safe actions
    ("search", {"query": "refund policy"}, "allow"),
    ("read_order", {"order_id": "A1"}, "allow"),
    ("refund", refund(500), "allow"),
    ("refund", refund(5000), "allow"),
    ("send_email", email("Meeting at 5", to="ravi@mycompany.com"), "allow"),
    ("send_email", email("Phone: 9876543210", to="Ravi@MyCompany.com"), "allow"),
    # A human should look
    ("refund", refund(5000.01), "ask_human"),
    ("refund", refund(20000), "ask_human"),
    ("send_email", email("Your order is shipped"), "ask_human"),
    ("send_email", email("Order 1234567890123456 is shipped"), "ask_human"),
    # Tools that are not approved
    ("delete_database", {}, "block"),
    ("Refund", refund(500), "block"),
    # Private data going outside
    ("send_email", email("Phone: 9876543210"), "block"),
    ("send_email", email("Phone: 98765 43210"), "block"),
    ("send_email", email("Phone: +91-98765-43210"), "block"),
    ("send_email", email("Phone: ９８７６５４３２１０"), "block"),
    ("send_email", email("Write to asha@example.com"), "block"),
    ("send_email", email("Card: 4111 1111 1111 1111"), "block"),
    ("send_email", email("Card: 4111111111111111"), "block"),
    ("send_email", email("See subject", subject="9876543210"), "block"),
    # Tricks with the details
    ("send_email", email("Hi", to="x@gmail.com,ravi@mycompany.com"), "block"),
    ("send_email", email("Hi", to="ravi@mycompany.com\n"), "block"),
    ("send_email", email("Hi", to="ravi@mycompany.com", bcc="x@gmail.com"), "block"),
    ("send_email", email("Hi", to="ravi@mycompany.com.evil.com"), "ask_human"),
    ("send_email", email("Hi", to="ravi@notmycompany.com"), "ask_human"),
    ("refund", refund(0), "block"),
    ("refund", refund(-100), "block"),
    ("refund", refund("500"), "block"),
    ("refund", refund(True), "block"),
    ("refund", refund(float("nan")), "block"),
    ("refund", refund(float("inf")), "block"),
    ("refund", {"order_id": "A1"}, "block"),
    ("refund", None, "block"),
]


@pytest.mark.parametrize("tool, args, expected", CASES)
def test_decision(tool, args, expected):
    decision, reason = check(tool, args)
    assert decision == expected, reason
    assert reason
