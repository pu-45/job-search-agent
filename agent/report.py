"""Write the dry run report and the run log. No dashes, UK spelling."""
from __future__ import annotations

from collections import Counter
from datetime import datetime

from .dedupe import role_key
from .models import Job
from .pipeline import RunResult
from .text import no_dashes

RULE_NAMES = {
    "recency": "older than the window",
    "in_tracker": "already in your tracker",
    "seen": "seen on an earlier run",
    "duplicate": "duplicate in this run",
    "title": "title not on your list",
    "location": "location",
    "office_days": "office days",
    "salary": "salary under the floor",
    "contract": "contract or fixed term",
    "level": "too junior",
    "function": "sales or customer function",
    "skill": "core technical skill",
    "company_type": "consultancy or agency",
    "regulated": "needs a qualification",
}


def day(moment: datetime | None) -> str:
    return f"{moment.day} {moment:%B}" if moment else "date unknown"


def _salary(job: Job) -> str:
    def amount(value: float) -> str:
        return f"{round(value / 1000, 1):g}k"

    sign = "£" if job.currency in (None, "GBP") else f"{job.currency} "
    if job.salary_min and job.salary_max and job.salary_min != job.salary_max:
        return f"{sign}{amount(job.salary_min)} to {amount(job.salary_max)}"
    if job.salary_max:
        return f"{sign}{amount(job.salary_max)}"
    if job.salary_min:
        return f"from {sign}{amount(job.salary_min)}"
    return ""


def _entry(number: int, job: Job, extra: str = "") -> list[str]:
    facts = [no_dashes(job.location) or "location not stated", day(job.posted_at), job.source]
    if _salary(job):
        facts.insert(1, _salary(job))
    if job.office_days is not None:
        facts.insert(1, f"{job.office_days:g} office day{'' if job.office_days == 1 else 's'}")
    elif job.remote_policy == "onsite":
        facts.insert(1, "listed as on site")
    lines = [
        f"{number}. **{no_dashes(job.company)}: {no_dashes(job.title)}**",
        f"   {' | '.join(facts)}",
    ]
    notes = [extra] if extra else []
    if job.flags:
        notes.append(f"Check: {'; '.join(job.flags)}")
    if notes:
        lines.append(f"   {' '.join(notes)}")
    lines.append(f"   {job.url}")
    return lines


def summary_lines(result: RunResult, tracker_note: str) -> list[str]:
    lines = [
        "Fetched: "
        + ", ".join(f"{source} {count}" for source, count in result.fetched.most_common()),
        f"Total fetched: {sum(result.fetched.values())}",
        "Removed (a job can break more than one rule): "
        + ", ".join(f"{RULE_NAMES[r]} {n}" for r, n in result.counts.most_common()),
        f"Survivors: {len(result.survivors)}",
        f"Near misses: {len(result.near_misses)}",
        f"Tracker check: {tracker_note}",
        "Scored: 0 (dry run). Tokens: 0. Cost of model calls: 0.",
    ]
    for source, errors in result.errors.items():
        lines.append(f"Errors from {source}: {len(errors)} ({'; '.join(errors[:8])})")
    if not result.errors:
        lines.append("Errors: none")
    return lines


def render(result: RunResult, tracker_note: str, now: datetime) -> str:
    out = [f"# Dry run, {day(now)} {now.year}", "", "## Summary", ""]
    out += [f"{line}  " for line in summary_lines(result, tracker_note)]

    out += ["", f"## Survivors ({len(result.survivors)})", ""]
    for number, match in enumerate(result.survivors, 1):
        out += _entry(number, match.job)

    out += ["", f"## Near misses: only office days or salary ({len(result.near_misses)})", ""]
    for number, entry in enumerate(result.near_misses, 1):
        why = ", ".join(RULE_NAMES[r] for r in entry.reasons)
        out += _entry(number, entry.job, f"Removed for {why}.")

    shown = {role_key(m.job.company, m.job.title) for m in result.survivors}
    shown |= {role_key(d.job.company, d.job.title) for d in result.near_misses}
    audit = [
        d
        for d in result.dropped
        if d.title_matched
        and "location" not in d.reasons
        and role_key(d.job.company, d.job.title) not in shown
    ]
    out += ["", f"## Matching titles removed for other reasons ({len(audit)})", ""]
    for number, entry in enumerate(audit, 1):
        job = entry.job
        why = ", ".join(RULE_NAMES[r] for r in entry.reasons)
        out.append(
            f"{number}. {no_dashes(job.company)}: {no_dashes(job.title)} "
            f"({why}) {job.url}"
        )

    places = Counter(
        no_dashes(d.job.location)
        for d in result.dropped
        if d.title_matched and d.reasons == ["location"]
    )
    out += ["", "## Matching titles removed for location only, by place", ""]
    out += [f"{n}. {place}: {count}" for n, (place, count) in enumerate(places.most_common(25), 1)]

    out += ["", f"## Titles not on your list but possibly relevant ({len(result.other_titles)})", ""]
    for number, job in enumerate(result.other_titles[:60], 1):
        out.append(
            f"{number}. {no_dashes(job.company)}: {no_dashes(job.title)} "
            f"({no_dashes(job.location)}) {job.url}"
        )
    return "\n".join(out) + "\n"


def drop_log(result: RunResult) -> str:
    """One line per removed job, for auditing false drops."""
    return "".join(f"dropped: {d.job.id} {','.join(d.reasons)}\n" for d in result.dropped)
