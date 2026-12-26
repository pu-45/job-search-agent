"""Rule filter cases. Each one is a short posting and the rules it should break."""
from datetime import datetime, timezone

import pytest
import yaml

from agent.models import Job
from agent.rules import Rules
from agent.sources.common import finish
from conftest import ROOT

RULES = Rules(yaml.safe_load((ROOT / "config" / "rules.yaml").read_text(encoding="utf-8")))


def make(**changes) -> Job:
    values = dict(
        id="t:1", company="Example Co", title="Product Operations Manager", location="London",
        remote_policy="unknown", office_days=None, salary_min=None, salary_max=None,
        currency=None, posted_at=datetime(2026, 12, 7, tzinfo=timezone.utc), url="https://x",
        source="ashby", description="", ats="ashby",
    )
    values.update(changes)
    return finish(Job(**values))


CASES = [
    # office days
    ("two days", dict(description="We work 2 days a week in the office."), []),
    ("hybrid four days", dict(description="Hybrid: 4 days a week in the office."), ["office_days"]),
    ("four in words", dict(description="You'll be in our office four days a week."), ["office_days"]),
    ("four days", dict(description="4 days per week in office."), ["office_days"]),
    ("five days", dict(description="5 days a week in the office."), ["office_days"]),
    ("full time office", dict(description="You will be in the office full-time."), ["office_days"]),
    ("fully on site", dict(description="This role is fully on-site."), ["office_days"]),
    ("onsite tag", dict(remote_policy="onsite"), ["office_days"]),
    ("onsite tag but two days", dict(remote_policy="onsite", description="2 days in the office."), []),
    ("two to three", dict(description="Hybrid, 2 to 3 days in the office."), []),
    ("at least four", dict(description="At least 4 days in the office."), ["office_days"]),
    ("eighty percent", dict(description="Spend 80% of your time in the office."), ["office_days"]),
    ("holiday days", dict(description="Hybrid office. 5 days holiday for volunteering."), []),
    ("home days", dict(description="Hybrid: 2 days in the office, 3 days from home."), []),
    ("onsite gym", dict(description="We have an on-site gym and 25 days holiday."), []),
    # salary
    ("under floor", dict(description="Salary: £25,000 - £35,000"), ["salary"]),
    ("top at floor", dict(description="Salary £30,000 to £40,000"), []),
    ("k range under", dict(description="Compensation: £20-30k plus equity"), ["salary"]),
    ("up to under", dict(description="Salary up to £38k."), ["salary"]),
    ("single under", dict(description="Base salary: £32,000 per annum."), ["salary"]),
    ("from only", dict(description="Salary from £50,000."), []),
    ("funding is not pay", dict(description="We raised £50,000,000 and offer great pay."), []),
    ("budget is not pay", dict(description="A £30,000 budget and a good salary."), []),
    ("euros", dict(salary_min=40000, salary_max=50000, currency="EUR"), []),
    ("not stated", dict(), []),
    # contract
    ("ftc title", dict(title="Programme Manager (12 month FTC)"), ["contract"]),
    ("fixed term text", dict(description="This is a fixed-term contract."), ["contract"]),
    ("maternity", dict(title="Operations Manager, Maternity Cover"), ["contract"]),
    ("contract type", dict(employment_type="Contract"), ["contract"]),
    ("temporary type", dict(employment_type="temporary"), ["contract"]),
    ("freelance title", dict(title="Freelance Delivery Lead"), ["contract"]),
    ("contracts as work", dict(description="You will manage supplier contracts."), []),
    ("permanent", dict(employment_type="Employee - Permanent"), []),
    # level
    ("intern", dict(title="Operations Intern"), ["level"]),
    ("junior", dict(title="Junior Delivery Manager"), ["level"]),
    ("graduate", dict(title="Graduate Scheme: Operations"), ["level"]),
    ("apprentice", dict(title="Apprentice Project Manager"), ["level"]),
    ("internal is not intern", dict(title="Internal Operations Manager"), []),
    # function
    ("account manager", dict(title="Account Manager, Operations"), ["function"]),
    ("sales", dict(title="Sales Operations Manager"), ["function"]),
    ("gtm", dict(title="GTM Programme Manager"), ["function"]),
    ("revops", dict(title="Revenue Operations Lead"), ["function"]),
    ("quota", dict(description="You will carry a quota."), ["function"]),
    ("revenue target", dict(description="Own your revenue target each quarter."), ["function"]),
    ("salesforce is fine", dict(title="Salesforce Delivery Manager"), []),
    # skills
    ("strong sql", dict(description="Strong SQL skills."), ["skill"]),
    ("sql optional", dict(description="Advanced SQL is nice to have."), []),
    ("developer title", dict(title="Automation Developer"), ["skill"]),
    # company type and qualifications
    ("consultancy", dict(company="Example Consulting"), ["company_type"]),
    ("billable", dict(description="You will have a utilisation target."), ["company_type"]),
    ("named exception", dict(company="Example Studio", description="We are a design consultancy."), []),
    ("acca", dict(description="You must be ACCA qualified."), ["regulated"]),
    ("cissp optional", dict(description="CISSP is a bonus."), []),
    # location
    ("brighton", dict(location="Brighton, United Kingdom"), []),
    ("remote uk", dict(location="Remote (UK)", remote_policy="remote"), []),
    ("manchester", dict(location="Manchester, United Kingdom"), ["location"]),
    ("new york", dict(location="New York"), ["location"]),
    ("london or new york", dict(location="New York; London"), []),
    ("london ontario", dict(location="London, Ontario, Canada"), ["location"]),
    ("remote usa", dict(location="Remote, United States", remote_policy="remote"), ["location"]),
    ("remote europe", dict(location="Remote, Europe", remote_policy="remote"), []),
    ("not given", dict(location=""), []),
    ("french spelling", dict(location="Londres"), []),
    ("remote limited to the US in the text",
     dict(location="Remote", remote_policy="remote",
          description="This role is remote and can be executed anywhere in the United States."),
     ["location"]),
    ("sectors are allowed", dict(company="A Charity", description="We are a law firm charity."), []),
    ("security clearance allowed", dict(description="SC clearance required."), []),
]


@pytest.mark.parametrize("name,changes,expected", CASES, ids=[c[0] for c in CASES])
def test_rule(name, changes, expected):
    assert RULES.evaluate(make(**changes)) == expected


def test_unknowns_are_flagged_not_dropped():
    job = make()
    assert RULES.evaluate(job) == []
    assert "salary not stated" in job.flags
    assert "office days not stated" in job.flags
