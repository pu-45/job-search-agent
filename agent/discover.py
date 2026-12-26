"""Work out which job board system a company uses and check that it answers."""
from __future__ import annotations

import re

from .sources import ATS
from .sources.common import get_json

_UK = re.compile(r"london|united kingdom|\buk\b|england|brighton", re.I)

LINK_PATTERNS = [
    ("greenhouse", r"greenhouse\.io/embed/job_board(?:/js)?\?for=([A-Za-z0-9_-]+)", None),
    ("greenhouse", r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)", None),
    ("greenhouse", r"(?:job-)?boards\.(?:eu\.)?greenhouse\.io/(?!embed)([A-Za-z0-9_-]+)", None),
    ("lever", r"jobs\.eu\.lever\.co/([A-Za-z0-9_.-]+)", "eu"),
    ("lever", r"jobs\.lever\.co/([A-Za-z0-9_.-]+)", None),
    ("ashby", r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)", None),
    ("ashby", r"api\.ashbyhq\.com/posting-api/job-board/([A-Za-z0-9_.%-]+)", None),
]


def slug_candidates(name: str) -> list[str]:
    words = re.sub(r"\([^)]*\)", " ", name.lower()).replace("&", " and ")
    words = re.findall(r"[a-z0-9]+", words)
    options = ["".join(words), "-".join(words)]
    if len(words) > 1 and words[-1] in ("ai", "io", "com", "health", "bank"):
        options.append("".join(words[:-1]))
    return list(dict.fromkeys(o for o in options if o))


def probe(ats: str, slug: str, region: str | None = None) -> dict | None:
    """Return job counts if the board exists and has jobs, otherwise None."""
    entry = {"name": slug, "ats": ats, "slug": slug, "region": region}
    try:
        jobs = ATS[ats].fetch(entry)
        board_name = None
        if ats == "greenhouse":
            board_name = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}").get("name")
    except Exception:
        return None
    if not jobs:
        return None
    return {
        "jobs": len(jobs),
        "uk": sum(1 for j in jobs if _UK.search(j.location)),
        "board_name": board_name,
    }


def links_in(text: str) -> list[tuple[str, str, str | None]]:
    found = []
    for ats, pattern, region in LINK_PATTERNS:
        for slug in re.findall(pattern, text):
            item = (ats, slug.rstrip("."), region)
            if item not in found:
                found.append(item)
    return found
