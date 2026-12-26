# Job search pipeline

Looking for a job had turned into a second job. Every morning I'd open the same boards, read the same boilerplate and still miss roles that went up the day before. So I built a pipeline that does the searching and filtering for me, and leaves every decision to me.

It never applies for a job, messages anyone or logs in as me. I read each role and make each application myself.

## What it does

When I run it, it pulls new roles from the Greenhouse, Lever and Ashby job boards of 93 companies on my watchlist, plus Welcome to the Jungle through Apify. It removes anything that breaks my hard rules and anything I've already seen or applied to. What's left is a short list I can read in a few minutes.

## How it works

1. **Fetch.** Each source runs on its own, so one board going down doesn't stop the run.
2. **Normalise.** Every job ends up in the same shape: company, title, location, office days, salary, posted date and link.
3. **Recency and dedupe.** Only roles from the last 7 days, and nothing I've seen before or already have in my application tracker.
4. **Hard rules.** Location, office days, salary floor, contract type, seniority and the functions I don't do. These run in plain Python before any model is called, so a role that breaks a rule costs nothing.
5. **Title match.** Only the role groups I'm targeting: product operations, AI delivery and automation, programme and delivery, business operations.
6. **Report.** The roles that survive, plus near misses. A near miss is a role that only failed on salary or office days, so I can make that call myself.

Scoring with Claude is built in but switched off for now. I'm scoring roles by hand while I check the rules are right, and I'll switch it back on for the top few roles a day once they are.

## Decisions I made on purpose

- **Rules before the model.** The first version sent every job to Claude. It was slow, and it spent money on roles I was never going to apply for. Now the model only ever sees what survives the rules.
- **Missing data never drops a job.** If an advert doesn't state the salary or office days, the role stays in and gets flagged. I'd rather read a role I don't want than miss one I do.
- **Every drop is logged with its reason.** One line per job, `dropped: <job id> <rule>`, so I can check for roles that were dropped by mistake.
- **Rules live in YAML, not code.** I can change the salary floor or add a title in `config/rules.yaml` and `config/titles.yaml` without touching Python. The salary, office day and company rules in this repo are examples, and my real ones are in a private copy.
- **Dry run first.** `--dry-run` fetches and filters but doesn't call a model, write to my sheet or save anything.
- **Guardrails for the agent that helped build it.** I built this with Claude Code. `CLAUDE.md` sets what it must never do: apply, message anyone, log in as me, change my rules without asking or commit secrets.

## What went wrong the first time

The first version looked like it worked. Every run showed green. But GitHub starts scheduled jobs late, so the check for 08:00 failed and the pipeline quietly skipped itself. Out of 223 scheduled runs, 9 actually ran. Another time it fetched 38 jobs, every scoring call failed because the API credit had run out, and it still reported success.

So the rebuild makes failure visible. Each source logs its own count and errors, one failing source can't take the run down, and every run ends with a summary of what was fetched, dropped, deduplicated and why.

## Run it

```
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
cp scoring_criteria.example.yaml scoring_criteria.yaml
python -m agent --dry-run
python -m pytest
```

The dry run writes `reports/dry_run_latest.md` (survivors, near misses and what was removed) and `logs/dry_run_drops.log` (one line per removed job).

To add a company, give the helper its careers page and paste the line it prints into `config/companies.yaml`:

```
python scripts/find_ats_slug.py https://example.com/careers "Example"
```

## Built with

Python, GitHub Actions, the Greenhouse, Lever and Ashby public job board APIs, Apify, Google Apps Script and Claude. There are 77 tests covering each source, the rules and the full pipeline.

## Where it's up to

Sources, rules, dedupe and the dry run are done. Next is switching the daily schedule back on, with a report posted as a GitHub issue so it lands in my inbox, and a Shortlist tab in my Google Sheet with a prefilled tracker link for each role. After that, a weekly search for companies that aren't on my watchlist yet, which I'll approve before anything is added.

The files in the root (`main.py`, `fetch_jobs.py`, `score_job.py`, `webhook.py`) are the first version. They'll be retired once the new daily report is running.
