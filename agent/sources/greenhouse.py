"""Greenhouse public job board API."""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .common import finish, get_json, parse_date


def url_for(entry: dict) -> str:
    return f"https://boards-api.greenhouse.io/v1/boards/{entry['slug']}/jobs?content=true"


def parse(payload: dict, entry: dict) -> list[Job]:
    jobs = []
    for item in payload.get("jobs", []):
        location = (item.get("location") or {}).get("name") or ""
        lowered = location.lower()
        remote = "remote" if "remote" in lowered else "hybrid" if "hybrid" in lowered else "unknown"
        published = parse_date(item.get("first_published"))
        job = Job(
            id=f"greenhouse:{entry['slug']}:{item['id']}",
            company=entry["name"],
            title=item.get("title", "").strip(),
            location=location,
            remote_policy=remote,
            office_days=None,
            salary_min=None,
            salary_max=None,
            currency=None,
            posted_at=published or parse_date(item.get("updated_at")),
            url=item.get("absolute_url", ""),
            source="greenhouse",
            description=html_to_text(item.get("content")),
            ats="greenhouse",
        )
        if not published and job.posted_at:
            job.flag("only a last updated date is given")
        jobs.append(finish(job))
    return jobs


def fetch(entry: dict) -> list[Job]:
    return parse(get_json(url_for(entry)), entry)
