"""Fetch, filter and match. Each source and each company board can fail on its own."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime

from .dedupe import SeenStore, role_key, window_start
from .models import Job
from .rules import Rules
from .sources import ATS, wttj
from .titles import Titles

ALL_SOURCES = ["greenhouse", "lever", "ashby", "wttj"]


@dataclass
class Matched:
    job: Job
    group: str
    score: int


@dataclass
class Dropped:
    job: Job
    reasons: list[str]
    title_matched: bool


@dataclass
class RunResult:
    fetched: Counter = field(default_factory=Counter)
    errors: dict[str, list[str]] = field(default_factory=dict)
    survivors: list[Matched] = field(default_factory=list)
    near_misses: list[Dropped] = field(default_factory=list)
    other_titles: list[Job] = field(default_factory=list)
    dropped: list[Dropped] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)


def fetch_all(companies: list[dict], sources: list[str], result: RunResult) -> list[Job]:
    jobs: list[Job] = []

    def board(entry: dict):
        try:
            return entry, ATS[entry["ats"]].fetch(entry), None
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", "")
            return entry, [], f"{entry['name']}: {type(exc).__name__} {status}".strip()

    boards = [c for c in companies if c.get("ats") in sources and c.get("slug")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for entry, found, error in pool.map(board, boards):
            result.fetched[entry["ats"]] += len(found)
            jobs.extend(found)
            if error:
                result.errors.setdefault(entry["ats"], []).append(error)

    # ATS jobs come first so they win over Welcome to the Jungle copies.
    if "wttj" in sources:
        errors: list[str] = []
        try:
            found = wttj.fetch(errors)
            result.fetched["wttj"] += len(found)
            jobs.extend(found)
        except Exception as exc:
            errors.append(f"whole source failed: {type(exc).__name__}")
        if errors:
            result.errors["wttj"] = errors

    return jobs


def filter_jobs(
    jobs: list[Job],
    rules: Rules,
    titles: Titles,
    seen: SeenStore,
    tracker_keys: set[str],
    now: datetime,
    result: RunResult,
) -> RunResult:
    since = window_start(now, seen.last_run, rules.config["recency_days"])
    near_rules = set(rules.config["near_miss_rules"])
    kept_keys: set[str] = set()

    def drop(job: Job, reasons: list[str], title_matched: bool = False) -> Dropped:
        entry = Dropped(job, reasons, title_matched)
        result.dropped.append(entry)
        result.counts.update(reasons)
        return entry

    for job in jobs:
        if job.posted_at is None:
            job.flag("posting date unknown")
        elif job.posted_at < since:
            drop(job, ["recency"])
            continue
        if role_key(job.company, job.title) in tracker_keys:
            drop(job, ["in_tracker"])
            continue
        if seen.contains(job):
            drop(job, ["seen"])
            continue

        reasons = rules.evaluate(job)
        match = titles.match(job.title)
        key = role_key(job.company, job.title)
        if reasons:
            entry = drop(job, reasons, title_matched=match is not None)
            if match and set(reasons) <= near_rules:
                result.near_misses.append(entry)
            continue
        if not match:
            drop(job, ["title"])
            if titles.worth_a_look(job.title):
                result.other_titles.append(job)
            continue
        if key in kept_keys:
            drop(job, ["duplicate"], title_matched=True)
            continue
        kept_keys.add(key)
        result.survivors.append(Matched(job, *match))

    # A role kept in one location is not also a near miss in another.
    unique: dict[str, Dropped] = {}
    for entry in result.near_misses:
        key = role_key(entry.job.company, entry.job.title)
        if key not in kept_keys:
            unique.setdefault(key, entry)
    result.near_misses = list(unique.values())
    result.survivors.sort(key=lambda m: m.score, reverse=True)
    return result
