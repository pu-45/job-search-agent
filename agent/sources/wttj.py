"""Welcome to the Jungle through Apify. Reuses the existing fetch_jobs.py."""
from __future__ import annotations

from ..models import Job
from ..text import html_to_text
from .common import finish, parse_date

_REMOTE = {"fulltime": "remote", "partial": "hybrid", "punctual": "hybrid", "no": "onsite"}
_PER_YEAR = {"yearly": 1, "annually": 1, "year": 1, "monthly": 12, "month": 12}


def parse(items: list[dict]) -> list[Job]:
    jobs = []
    for item in items:
        offices = item.get("offices") or []
        places = [", ".join(v for v in (o.get("city"), o.get("country")) if v) for o in offices]
        location = "; ".join(dict.fromkeys(p for p in places if p))
        factor = _PER_YEAR.get(str(item.get("salaryPeriod") or "yearly").lower())
        low = item.get("salaryMin") if factor else None
        high = item.get("salaryMax") if factor else None
        sections = [item.get("summary") or ""]
        sections += [html_to_text(item.get(k)) for k in ("description", "profile")]
        sectors = [s for s in item.get("sectors") or [] if isinstance(s, str)]
        job = Job(
            id=f"wttj:{item.get('id') or item.get('url')}",
            company=item.get("organizationName") or "Unknown",
            title=(item.get("name") or "").strip(),
            location=location,
            remote_policy=_REMOTE.get(str(item.get("remote") or "").lower(), "unknown"),
            office_days=None,
            salary_min=low * factor if low else None,
            salary_max=high * factor if high else None,
            currency=item.get("salaryCurrency") if (low or high) else None,
            posted_at=parse_date(item.get("publishedAt")),
            url=item.get("url") or "",
            source="wttj",
            description="\n".join(s for s in sections if s),
            ats=None,
            employment_type=str(item.get("contractType") or ""),
            sector=" / ".join([item.get("organizationIndustry") or "", *sectors]).strip(" /"),
        )
        jobs.append(finish(job))
    return jobs


def fetch(errors: list[str]) -> list[Job]:
    from fetch_jobs import fetch_jobs  # imported late: needs the Apify token

    return parse(fetch_jobs(errors))
