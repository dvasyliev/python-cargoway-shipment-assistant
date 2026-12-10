"""Replace personal details with placeholders before text goes to the model."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"\+?\d[\d ()-]{7,}\d")


def mask(text: str, name: str, email: str, phone: str) -> str:
    """The customer's own details become [NAME], [EMAIL] and [PHONE], in any letter case.

    Every part of the name is masked as a whole word, so "EMILY" and "Carter" are masked on their own.
    Any other email or phone number in the text is masked by its pattern.
    """
    for value, placeholder in ((email, "[EMAIL]"), (phone, "[PHONE]")):
        if value:
            text = re.sub(re.escape(value), placeholder, text, flags=re.IGNORECASE)
    for part in name.split():
        text = re.sub(rf"\b{re.escape(part)}\b", "[NAME]", text, flags=re.IGNORECASE)
    text = EMAIL.sub("[EMAIL]", text)
    return PHONE.sub("[PHONE]", text)
