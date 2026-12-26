"""Lever public postings API. EU accounts use a separate host."""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .common import finish, get_json, parse_date

_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite"}


def url_for(entry: dict) -> str:
    host = "api.eu.lever.co" if entry.get("region") == "eu" else "api.lever.co"
    return f"https://{host}/v0/postings/{entry['slug']}?mode=json"


def parse(payload: list, entry: dict) -> list[Job]:
    jobs = []
    for item in payload:
        categories = item.get("categories") or {}
        places = categories.get("allLocations") or [categories.get("location") or ""]
        location = "; ".join(p for p in places if p)
        country = item.get("country")
        # A country code of GB means any UK place or plain "Remote" is in the UK.
        if country and (not location or location.lower() == "remote"):
            location = f"{location} {'United Kingdom' if country == 'GB' else country}".strip()

        sections = [item.get("descriptionPlain") or ""]
        for block in item.get("lists") or []:
            sections.append(f"{block.get('text', '')}\n{html_to_text(block.get('content'))}")
        sections.append(item.get("additionalPlain") or "")

        pay = item.get("salaryRange") or {}
        yearly = "year" in str(pay.get("interval", "")).lower()
        job = Job(
            id=f"lever:{entry['slug']}:{item['id']}",
            company=entry["name"],
            title=item.get("text", "").strip(),
            location=location,
            remote_policy=_WORKPLACE.get(str(item.get("workplaceType", "")).lower(), "unknown"),
            office_days=None,
            salary_min=pay.get("min") if yearly else None,
            salary_max=pay.get("max") if yearly else None,
            currency=pay.get("currency") if yearly else None,
            posted_at=parse_date(item.get("createdAt")),
            url=item.get("hostedUrl", ""),
            source="lever",
            description="\n".join(s for s in sections if s.strip()),
            ats="lever",
            employment_type=categories.get("commitment") or "",
        )
        jobs.append(finish(job))
    return jobs


def fetch(entry: dict) -> list[Job]:
    return parse(get_json(url_for(entry)), entry)
