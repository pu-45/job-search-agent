import json

from agent.sources import ashby, greenhouse, lever, wttj
from conftest import ROOT

ENTRY = {"name": "Example Co", "slug": "example"}


def fixture(name):
    return json.loads((ROOT / "tests" / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))


def test_greenhouse():
    first, second = greenhouse.parse(fixture("greenhouse"), ENTRY)
    assert first.id == "greenhouse:example:101"
    assert (first.salary_min, first.salary_max, first.currency) == (65000, 80000, "GBP")
    assert first.office_days == 2
    assert first.posted_at.day == 4
    assert "<" not in first.description
    assert "only a last updated date is given" in second.flags


def test_lever():
    first, second = lever.parse(fixture("lever"), ENTRY)
    assert first.location == "Remote United Kingdom"
    assert first.remote_policy == "remote"
    assert first.salary_max == 85000
    assert "Organised" in first.description
    assert second.employment_type == "Fixed Term"


def test_ashby_skips_unlisted():
    jobs = ashby.parse(fixture("ashby"), ENTRY)
    assert [j.id for j in jobs] == ["ashby:example:one", "ashby:example:two"]
    assert jobs[0].location == "Brighton, United Kingdom"
    assert (jobs[0].salary_min, jobs[0].salary_max) == (62000, 72000)
    assert jobs[1].remote_policy == "onsite"


def test_wttj_monthly_pay_becomes_yearly():
    (job,) = wttj.parse(fixture("wttj"))
    assert (job.salary_min, job.salary_max) == (66000, 78000)
    assert job.remote_policy == "hybrid"
    assert job.location == "London, United Kingdom"
