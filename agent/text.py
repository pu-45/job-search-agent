"""Small text helpers."""
from __future__ import annotations

import html
import re

from bs4 import BeautifulSoup

_BLOCK_TAGS = ["p", "li", "br", "h1", "h2", "h3", "h4", "h5", "div", "tr"]
# Long dashes anywhere, or a hyphen used as a dash (with spaces round it).
_DASHES = re.compile(r"\s*[‒-―−]\s*|\s+-+\s+|\s+-+$|^-+\s+")


def html_to_text(value: str | None) -> str:
    if not value:
        return ""
    soup = BeautifulSoup(html.unescape(value), "html.parser")
    for tag in soup.find_all(_BLOCK_TAGS):
        tag.append("\n")
    text = soup.get_text(" ").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def no_dashes(value: str) -> str:
    """Remove dashes from text the agent shows to Paul. Hyphenated words stay."""
    return _DASHES.sub(", ", value or "").strip(" ,")
