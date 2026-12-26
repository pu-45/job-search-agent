"""Recency window and duplicate checks.

data/seen_jobs.json holds only ids, company and title keys and dates.
Job descriptions are never stored.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from .models import Job
from .titles import normalise_title


def role_key(company: str, title: str) -> str:
    name = re.sub(r"\([^)]*\)", " ", company.lower())
    name = re.sub(r"\b(ltd|limited|inc|plc|llp|gmbh)\b", " ", name)
    name = re.sub(r"[^a-z0-9]+", "", name)
    role = re.sub(r"\([^)]*\)", " ", title)
    return f"{name}|{normalise_title(role).strip()}"


class SeenStore:
    def __init__(self, path: Path):
        self.path = path
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.seen: dict[str, str] = data.get("seen", {})
        last = data.get("last_successful_run")
        self.last_run = datetime.fromisoformat(last) if last else None

    def contains(self, job: Job) -> bool:
        return job.id in self.seen or role_key(job.company, job.title) in self.seen

    def add(self, job: Job, when: datetime) -> None:
        day = when.date().isoformat()
        self.seen.setdefault(job.id, day)
        self.seen.setdefault(role_key(job.company, job.title), day)

    def save(self, when: datetime) -> None:
        """Called only after a successful real run, never in a dry run."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"last_successful_run": when.isoformat(), "seen": dict(sorted(self.seen.items()))}
        self.path.write_text(json.dumps(data, indent=1), encoding="utf-8")


def window_start(now: datetime, last_run: datetime | None, days: int) -> datetime:
    """The last run if it is recent, otherwise the full recency window."""
    oldest = now - timedelta(days=days)
    return max(oldest, last_run) if last_run else oldest
