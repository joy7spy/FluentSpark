import re

BLOCKED = {"idiot", "stupid", "moron", "kill yourself", "kys", "loser", "slut", "bitch", "fuck", "shit", "nigger", "faggot", "retard"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?\d[\s().-]?){9,}(?!\d)")
URL = re.compile(r"(https?://|www\.)\S+", re.I)
CRISIS = re.compile(r"\b(suicide|kill myself|end my life|self[- ]harm|want to die)\b", re.I)


def check_text(text):
    """Returns an error string if the text breaks community rules, else None."""
    low = text.lower()
    if any(re.search(rf"\b{re.escape(w)}\b", low) for w in BLOCKED):
        return "Please keep SparkSpace kind and respectful. Remove offensive words and try again."
    if EMAIL.search(text) or PHONE.search(text) or URL.search(text):
        return "To protect your anonymity, don't share emails, phone numbers or links."
    return None


def needs_support(text):
    return bool(CRISIS.search(text))
