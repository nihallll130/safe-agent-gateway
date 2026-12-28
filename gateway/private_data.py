"""Finds phone numbers, email addresses and card numbers in a piece of text."""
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


def find_private_data(text):
    """Returns the kinds of private data in the text, e.g. ["phone number"]."""
    # Turns look-alike characters, such as full-width digits, into normal ones.
    text = unicodedata.normalize("NFKC", text)

    found = []
    if any(is_real_card(match) for match in CARD.findall(text)):
        found.append("card number")
    if PHONE.search(text):
        found.append("phone number")
    if EMAIL.search(text):
        found.append("email address")
    return found
