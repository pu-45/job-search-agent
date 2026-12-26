"""Match job titles against config/titles.yaml."""
from __future__ import annotations

import re


def normalise_title(title: str) -> str:
    text = title.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\bops\b", "operations", text)
    text = re.sub(r"\bprogram\b", "programme", text)
    return f" {' '.join(text.split())} "


class Titles:
    def __init__(self, config: dict):
        self.groups = [
            (group, [normalise_title(t) for t in terms]) for group, terms in config["include"].items()
        ]
        self.exclude = [normalise_title(t) for t in config["exclude"]]
        self.review = [normalise_title(t) for t in config["review_words"]]

    def match(self, title: str) -> tuple[str, int] | None:
        """Return (group, score) for the best matching group. Higher scores are better."""
        text = normalise_title(title)
        if any(term in text for term in self.exclude):
            return None
        for position, (group, terms) in enumerate(self.groups):
            if any(term in text for term in terms):
                return group, len(self.groups) - position
        return None

    def worth_a_look(self, title: str) -> bool:
        text = normalise_title(title)
        if any(term in text for term in self.exclude):
            return False
        return any(term in text for term in self.review)
