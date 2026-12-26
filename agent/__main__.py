"""Command line entry point: python -m agent --dry-run"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv

from .dedupe import SeenStore
from .pipeline import ALL_SOURCES, RunResult, fetch_all, filter_jobs
from .report import drop_log, render, summary_lines
from .rules import Rules
from .titles import Titles
from .tracker import TrackerUnavailable, keys_from_file, keys_from_sheet

ROOT = Path(__file__).resolve().parent.parent


def load_yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent")
    parser.add_argument("--dry-run", action="store_true", help="fetch, filter and print only")
    parser.add_argument("--sources", default=",".join(ALL_SOURCES))
    parser.add_argument("--tracker-file", type=Path, help="JSON list of [company, title]")
    args = parser.parse_args(argv)
    if not args.dry_run:
        parser.error("only --dry-run exists until milestone 3")

    load_dotenv(ROOT / ".env")
    now = datetime.now(timezone.utc)
    try:
        if args.tracker_file:
            tracker_keys = keys_from_file(args.tracker_file)
            tracker_note = f"{len(tracker_keys)} roles from a local copy"
        else:
            tracker_keys = keys_from_sheet()
            tracker_note = f"{len(tracker_keys)} roles from the sheet"
    except TrackerUnavailable as exc:
        tracker_keys, tracker_note = set(), f"SKIPPED, {exc}"

    result = RunResult()
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    jobs = fetch_all(load_yaml("companies.yaml")["companies"], sources, result)
    filter_jobs(
        jobs,
        Rules(load_yaml("rules.yaml")),
        Titles(load_yaml("titles.yaml")),
        SeenStore(ROOT / "data" / "seen_jobs.json"),
        tracker_keys,
        now,
        result,
    )

    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    report = ROOT / "reports" / "dry_run_latest.md"
    log = ROOT / "logs" / "dry_run_drops.log"
    report.write_text(render(result, tracker_note, now), encoding="utf-8")
    log.write_text(drop_log(result), encoding="utf-8")

    print("\n".join(summary_lines(result, tracker_note)))
    print(f"Report: {report}\nDrop log: {log}")
    # Nothing fetched at all means something is broken, so show the run as failed.
    return 0 if jobs else 1


if __name__ == "__main__":
    sys.exit(main())
