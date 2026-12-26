"""Hard rules from config/rules.yaml. No model calls happen here."""
from __future__ import annotations

import re

from .models import Job


def _term_regex(terms: list[str]) -> re.Pattern[str]:
    parts = sorted((re.escape(t.lower()) for t in terms), key=len, reverse=True)
    joined = "|".join(p.replace(r"\ ", r"[\s-]+") for p in parts)
    return re.compile(rf"(?<![a-z0-9])(?:{joined})(?![a-z0-9])", re.I)


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?;])\s+|\n", text) if s]


class Rules:
    def __init__(self, config: dict):
        self.config = config
        loc = config["location"]
        self._allowed = _term_regex(loc["allowed"])
        self._uk = _term_regex(loc["uk"])
        self._europe = _term_regex(loc["europe"])
        self._outside = _term_regex(loc["outside"])
        self._level = _term_regex(config["level"]["title_terms"])
        self._function = _term_regex(config["function"]["title_terms"])
        self._skill = _term_regex(config["skill"]["title_terms"])
        self._consultancies = {n.lower() for n in config["company_type"]["names"]}
        self._exceptions = {n.lower() for n in config["company_type"]["exceptions"]}

    def evaluate(self, job: Job) -> list[str]:
        """Return the names of every rule the job breaks, and flag unknowns."""
        checks = [
            ("location", self._location),
            ("office_days", self._office_days),
            ("salary", self._salary),
            ("contract", self._contract),
            ("level", self._level_rule),
            ("function", self._function_rule),
            ("skill", self._skill_rule),
            ("company_type", self._company_type),
            ("regulated", self._regulated),
        ]
        return [name for name, check in checks if check(job)]

    def _location(self, job: Job) -> bool:
        if not self._allowed.search(job.location or "") and _any(
            self.config["location"]["text_patterns"], job.description
        ):
            return True
        # Each part is one place, for example "London; New York".
        parts = [p for p in re.split(r"[;|/]|\bor\b", job.location or "", flags=re.I) if p.strip()]
        if not parts:
            job.flag("location not stated")
            return False
        remote = job.remote_policy == "remote"
        verdicts = []
        for part in parts:
            part_remote = remote or "remote" in part.lower()
            outside = bool(self._outside.search(part))
            allowed = self._allowed.search(part)
            # "London, Ontario" is not London.
            if allowed and not re.search(r"ontario|canada|united states|\busa\b", part, re.I):
                return False
            if self._uk.search(part):
                verdicts.append("uk_remote" if part_remote else ("outside" if outside else "uk"))
            elif outside:
                verdicts.append("outside")
            elif self._europe.search(part):
                verdicts.append("europe" if part_remote else "unclear")
            elif part_remote:
                verdicts.append("remote_unknown")
            else:
                verdicts.append("unclear")
        if "uk_remote" in verdicts:
            return False
        notes = {
            "uk": "UK but town not stated",
            "europe": "remote in Europe, check the UK is included",
            "remote_unknown": "remote but country not stated",
            "unclear": "location unclear",
        }
        for verdict, note in notes.items():
            if verdict in verdicts:
                job.flag(note)
                return False
        return True

    def _office_days(self, job: Job) -> bool:
        limit = self.config["office_days"]["drop_at"]
        if job.office_days is not None:
            if job.office_days >= limit:
                return True
            if job.office_days_max and job.office_days_max >= limit:
                job.flag(f"office days may reach {job.office_days_max:g}")
            return False
        if job.remote_policy == "onsite":
            return True
        if job.remote_policy != "remote":
            job.flag("office days not stated")
        return False

    def _salary(self, job: Job) -> bool:
        floor = self.config["salary"]["floor_gbp"]
        if job.salary_min is None and job.salary_max is None:
            job.flag("salary not stated")
            return False
        if job.currency not in (None, "GBP"):
            job.flag(f"salary stated in {job.currency}")
            return False
        if job.salary_max is not None:
            return job.salary_max < floor
        if job.salary_min < floor:
            job.flag("salary starts under the floor, top not stated")
        return False

    def _contract(self, job: Job) -> bool:
        cfg = self.config["contract"]
        kind = job.employment_type.lower().replace("-", " ")
        if any(re.search(rf"\b{re.escape(t)}\b", kind) for t in cfg["employment_types"]):
            return True
        return _any(cfg["title_patterns"], job.title) or _any(cfg["text_patterns"], job.description)

    def _level_rule(self, job: Job) -> bool:
        kinds = self.config["level"]["employment_types"]
        if any(k in job.employment_type.lower() for k in kinds if k != "intern"):
            return True
        if re.search(r"\bintern\b", job.employment_type, re.I):
            return True
        return bool(self._level.search(job.title))

    def _function_rule(self, job: Job) -> bool:
        if self._function.search(job.title):
            return True
        return _any(self.config["function"]["text_patterns"], job.description)

    def _skill_rule(self, job: Job) -> bool:
        if self._skill.search(job.title):
            return True
        cfg = self.config["skill"]
        for sentence in _sentences(job.description):
            for skill in cfg["core_skills"]:
                if not re.search(rf"\b{skill}\b", sentence, re.I):
                    continue
                core = re.search(
                    rf"{cfg['strong_words']}[^.\n]{{0,40}}\b{skill}\b"
                    rf"|\b{skill}\b[^.\n]{{0,30}}{cfg['required_words']}",
                    sentence,
                    re.I,
                )
                if core and not re.search(cfg["optional_words"], sentence, re.I):
                    return True
                job.flag("mentions SQL, BI or modelling")
        return False

    def _company_type(self, job: Job) -> bool:
        name = job.company.strip().lower()
        if name in self._exceptions:
            return False
        if name in self._consultancies:
            return True
        if _any(self.config["company_type"]["text_patterns"], job.description):
            return True
        if re.search(r"consult|agency|recruit", job.sector, re.I):
            job.flag("listed under consulting or agency")
        return False

    def _regulated(self, job: Job) -> bool:
        cfg = self.config["regulated"]
        for sentence in _sentences(job.description):
            for qualification in cfg["qualifications"]:
                # Acronyms are matched with their capitals so ordinary words do not count.
                found = re.search(
                    rf"\b{qualification}\b",
                    sentence,
                    re.I if qualification.islower() else 0,
                )
                if not found:
                    continue
                if re.search(cfg["required_words"], sentence, re.I) and not re.search(
                    cfg["optional_words"], sentence, re.I
                ):
                    return True
        return False
