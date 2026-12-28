"""Finds and hides phone numbers, email addresses and card numbers."""
import re
import unicodedata

# An Indian mobile number: 10 digits starting with 6 to 9, with an optional
# +91 or 0 in front. Spaces, dots and dashes are allowed between the digits.
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s.-]*|0)?[6-9](?:[\s.-]*\d){9}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A card number: 13 to 19 digits, also with spaces, dots or dashes.
CARD = re.compile(r"(?<!\d)\d(?:[\s.-]*\d){12,18}(?!\d)")


def is_real_card(number):
    """The Luhn check. Every real card number passes it, and only about
    1 in 10 random numbers do, so it removes most false alarms."""
    digits = [int(d) for d in number if d.isdigit()]
    total = 0
    for position, digit in enumerate(reversed(digits)):
        if position % 2 == 1:  # double every second digit, from the right
            digit = digit * 2
            if digit > 9:
                digit = digit - 9
        total += digit
    return total % 10 == 0


def hide_card(match):
    digits = re.sub(r"\D", "", match[0])
    if not is_real_card(digits):
        return match[0]
    return "*" * (len(digits) - 4) + digits[-4:]


def hide_phone(match):
    digits = re.sub(r"\D", "", match[0])[-10:]  # without +91 or 0
    return digits[:2] + "******" + digits[-2:]


def hide_email(match):
    name, domain = match[0].split("@")
    return name[0] + "***@" + domain


def hide_private_data(text):
    """Returns the text with private data hidden, and the kinds it found.

    "Call 9876543210" becomes ("Call 98******10", ["phone number"])."""
    # Turns look-alike characters, such as full-width digits, into normal ones.
    text = unicodedata.normalize("NFKC", text)

    found = []
    # Cards go first, so that part of a card number is not taken for a phone.
    for kind, pattern, hide in [
        ("card number", CARD, hide_card),
        ("phone number", PHONE, hide_phone),
        ("email address", EMAIL, hide_email),
    ]:
        hidden = pattern.sub(hide, text)
        if hidden != text:
            found.append(kind)
        text = hidden
    return text, found


def hide_everywhere(value):
    """Hides private data in every part of an agent's details."""
    if isinstance(value, dict):
        return {hide_everywhere(k): hide_everywhere(v) for k, v in value.items()}
    if isinstance(value, list):
        return [hide_everywhere(item) for item in value]
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        hidden, found = hide_private_data(str(value))
        return hidden if found else value
    return value
