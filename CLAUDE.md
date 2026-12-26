# Job sourcing agent

Spec held privately by Paul.

## Who this is for

Paul Ugoh. His profile, target roles and real settings are in a private copy. The values in config/ here are examples.

## Never

1. Never apply to a job, message anyone or log in anywhere as Paul.
2. Never add companies to config/companies.yaml or change config/rules.yaml without his approval.
3. Never write a dash or an em dash in text generated for him. Use UK spelling.
4. Never commit or print secrets, or commit the descriptions of rejected roles.

## Working agreement

1. Build one milestone at a time. Stop after each and show what was built, with a real dry run where relevant.
2. If the spec and the repo disagree, say so instead of picking one.

## Commands

```
python -m agent --dry-run
python -m pytest
python scripts/find_ats_slug.py <careers url> "<name>"
```
