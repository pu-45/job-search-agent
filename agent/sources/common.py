"""Shared helpers for the sources."""
from __future__ import annotations

from datetime import datetime, timezone

import requests

from ..models import Job
from ..parse import office_days, salary_gbp

HEADERS = {"User-Agent": "job-board-reader", "Accept": "application/json"}
TIMEOUT = 30


def get_json(url: str):
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def parse_date(value) -> datetime | None:
    """Accept ISO strings and millisecond timestamps."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, OSError, OverflowError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def finish(job: Job) -> Job:
    """Fill office days and salary from the text when the source gave no figures."""
    text = f"{job.title}\n{job.location}\n{job.description}"
    if job.office_days is None:
        job.office_days, job.office_days_max = office_days(text)
    if job.office_days is not None and job.office_days >= 5 and job.remote_policy != "remote":
        job.remote_policy = "onsite"
    elif job.office_days is not None and job.remote_policy in ("onsite", "unknown"):
        # The wording gives a day count, which is more precise than an "on site" tag.
        job.remote_policy = "hybrid"
    if job.salary_min is None and job.salary_max is None:
        job.salary_min, job.salary_max = salary_gbp(text)
        if job.salary_min is not None or job.salary_max is not None:
            job.currency = "GBP"
    return job
