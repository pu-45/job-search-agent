from datetime import datetime, timedelta, timezone

import yaml

from agent.dedupe import SeenStore, role_key, window_start
from agent.pipeline import RunResult, filter_jobs
from agent.report import render
from agent.rules import Rules
from agent.text import no_dashes
from agent.titles import Titles
from agent.tracker import TrackerUnavailable, keys_from_sheet
from conftest import ROOT
from test_rules import make

NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)


def config(name):
    return yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8"))


def run(jobs, tmp_path, tracker=frozenset()):
    return filter_jobs(
        jobs, Rules(config("rules.yaml")), Titles(config("titles.yaml")),
        SeenStore(tmp_path / "seen.json"), set(tracker), NOW, RunResult(),
    )


def test_titles():
    titles = Titles(config("titles.yaml"))
    assert titles.match("Senior Product Ops Manager")[0] == "product_operations"
    assert titles.match("Technical Program Manager")[0] == "technical_programme"
    assert titles.match("Senior Project Manager")[0] == "programme_delivery"
    assert titles.match("Project Manager") is None
    assert titles.match("Warehouse Operations Manager") is None


def test_recency_dedupe_and_near_misses(tmp_path):
    jobs = [
        make(id="a", title="Delivery Manager"),
        make(id="b", title="Delivery Manager"),
        make(id="c", title="Operations Lead", posted_at=NOW - timedelta(days=9)),
        make(id="d", title="Chief of Staff"),
        make(id="e", title="Programme Manager", description="4 days a week in the office."),
        make(id="f", title="Business Operations Manager", location="Paris"),
    ]
    result = run(jobs, tmp_path, tracker={role_key("Example Co Ltd", "Chief of Staff")})
    assert [m.job.id for m in result.survivors] == ["a"]
    assert [d.job.id for d in result.near_misses] == ["e"]
    reasons = {d.job.id: d.reasons for d in result.dropped}
    assert reasons["b"] == ["duplicate"]
    assert reasons["c"] == ["recency"]
    assert reasons["d"] == ["in_tracker"]
    assert reasons["f"] == ["location"]


def test_second_run_shows_nothing_twice(tmp_path):
    store = SeenStore(tmp_path / "seen.json")
    job = make(id="a", title="Delivery Manager")
    store.add(job, NOW)
    store.save(NOW)
    assert run([job], tmp_path).survivors == []
    assert "Example text" not in (tmp_path / "seen.json").read_text(encoding="utf-8")


def test_window_never_exceeds_seven_days():
    assert window_start(NOW, None, 7) == NOW - timedelta(days=7)
    assert window_start(NOW, NOW - timedelta(days=30), 7) == NOW - timedelta(days=7)
    assert window_start(NOW, NOW - timedelta(days=1), 7) == NOW - timedelta(days=1)


def test_report_has_no_dashes(tmp_path):
    job = make(id="a", title="Delivery Manager - Payments — London", url="https://x/y")
    report = render(run([job], tmp_path), "none", NOW)
    assert "Delivery Manager, Payments, London" in report
    assert not any(c in report for c in "–—")
    assert " - " not in report
    assert no_dashes("Hawk-Eye") == "Hawk-Eye"


def test_tracker_never_posts_to_the_old_script(monkeypatch):
    monkeypatch.setenv("GOOGLE_SHEETS_WEBHOOK_URL", "https://example.invalid/exec")
    monkeypatch.setenv("TRACKER_READ_TOKEN", "test")

    class Old:
        def json(self):
            return {"status": "ok"}

    def forbidden(*args, **kwargs):
        raise AssertionError("must not post to the old script")

    monkeypatch.setattr("agent.tracker.requests.get", lambda *a, **k: Old())
    monkeypatch.setattr("agent.tracker.requests.post", forbidden)
    try:
        keys_from_sheet()
    except TrackerUnavailable:
        return
    raise AssertionError("expected TrackerUnavailable")
