"""The one job format every source is converted into."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Job:
    id: str
    company: str
    title: str
    location: str
    remote_policy: str  # remote, hybrid, onsite or unknown
    office_days: float | None  # minimum days a week the posting requires
    salary_min: float | None
    salary_max: float | None
    currency: str | None
    posted_at: datetime | None
    url: str
    source: str  # greenhouse, lever, ashby or wttj
    description: str
    ats: str | None
    # Extra facts some sources give us, used by the rules.
    office_days_max: float | None = None
    employment_type: str = ""
    sector: str = ""
    flags: list[str] = field(default_factory=list)

    def flag(self, text: str) -> None:
        if text not in self.flags:
            self.flags.append(text)
