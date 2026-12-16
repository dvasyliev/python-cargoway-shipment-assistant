"""Filters for every answer, whatever the model wrote."""

import re
from urllib.parse import urlparse

ALLOWED_HOSTS = {"cargoway.example", "www.cargoway.example"}
URL = re.compile(r"https?://[^\s)>\]]+")


def strip_outside_links(text: str) -> str:
    """Remove every link that does not lead to a Cargoway site."""

    def check(match: re.Match) -> str:
        host = (urlparse(match.group(0)).hostname or "").lower()
        return match.group(0) if host in ALLOWED_HOSTS else "[link removed]"

    return URL.sub(check, text)
