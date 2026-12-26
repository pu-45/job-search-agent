"""Ashby public job board API."""
from __future__ import annotations

from urllib.parse import quote

from ..models import Job
from ..text import html_to_text
from .common import finish, get_json, parse_date

_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite"}


def url_for(entry: dict) -> str:
    name = quote(entry["slug"])
    return f"https://api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true"


def _place(location: str, address: dict | None) -> str:
    postal = (address or {}).get("postalAddress") or {}
    country = postal.get("addressCountry") or ""
    if country and country.lower() not in location.lower():
        return f"{location}, {country}".strip(", ")
    return location


def _salary(item: dict) -> tuple[float | None, float | None, str | None]:
    parts = (item.get("compensation") or {}).get("summaryComponents") or []
    for part in parts:
        if part.get("compensationType") == "Salary" and "YEAR" in str(part.get("interval", "")):
            return part.get("minValue"), part.get("maxValue"), part.get("currencyCode")
    return None, None, None


def parse(payload: dict, entry: dict) -> list[Job]:
    jobs = []
    for item in payload.get("jobs", []):
        if item.get("isListed") is False:
            continue
        places = [_place(item.get("location") or "", item.get("address"))]
        for other in item.get("secondaryLocations") or []:
            places.append(_place(other.get("location") or "", other.get("address")))
        policy = _WORKPLACE.get(str(item.get("workplaceType") or "").lower(), "unknown")
        if policy == "unknown" and item.get("isRemote"):
            policy = "remote"
        low, high, currency = _salary(item)
        job = Job(
            id=f"ashby:{entry['slug']}:{item['id']}",
            company=entry["name"],
            title=item.get("title", "").strip(),
            location="; ".join(p for p in places if p),
            remote_policy=policy,
            office_days=None,
            salary_min=low,
            salary_max=high,
            currency=currency,
            posted_at=parse_date(item.get("publishedAt")),
            url=item.get("jobUrl", ""),
            source="ashby",
            description=item.get("descriptionPlain") or html_to_text(item.get("descriptionHtml")),
            ats="ashby",
            employment_type=item.get("employmentType") or "",
        )
        jobs.append(finish(job))
    return jobs


def fetch(entry: dict) -> list[Job]:
    return parse(get_json(url_for(entry)), entry)
