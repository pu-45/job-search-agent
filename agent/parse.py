"""Read office days and salary out of free text.

Both parsers prefer to return nothing over guessing, because a wrong guess
drops a job that should have been kept.
"""
from __future__ import annotations

import re

_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_N = r"(?:one|two|three|four|five|[1-5])"
_SEP = r"\s*(?:-|–|—|to|or|/)\s*"

_DAYS = re.compile(rf"\b({_N})(?:{_SEP}({_N}))?\s*\+?\s*(?:x\s*)?days?\b", re.I)
_TIMES = re.compile(rf"\b(once|twice|{_N} times) (?:a|per|each) week\b", re.I)
_OFFICE = re.compile(r"office|in[- ]person|on[- ]?site|\bhq\b|hybrid|\bour hub\b", re.I)
_NOT_OFFICE_AFTER = re.compile(
    r"^\W*(?:(?:a|per|each|every)\s+week\s+)?(?:of\s+)?(?:\w+\s+){0,2}?"
    r"(?:holiday|annual leave|leave\b|volunteer|abroad|from anywhere|from home|remote"
    r"|a year|per year|notice|sick|training|off\b|a month|per month)",
    re.I,
)
_FULL_TIME_OFFICE = re.compile(
    r"in (?:the|our) office full[- ]time"
    r"|full[- ]time (?:in|from|at) (?:the|our) office"
    r"|fully (?:office[- ]based|on[- ]?site|in[- ]office|in[- ]person)"
    r"|(?:this|the) (?:role|position) is (?:an? )?(?:fully |100% )?"
    r"(?:on[- ]?site|office[- ]based|in[- ]office)",
    re.I,
)
_PERCENT = re.compile(
    r"(\d{2,3})\s?%\s+(?:of\s+(?:your|the)\s+(?:time|week)\s+)?(?:in|from|at)\s+(?:the|our)\s+office",
    re.I,
)


def _number(token: str) -> int:
    return _WORDS.get(token.lower(), 0) or int(token)


def office_days(text: str) -> tuple[float | None, float | None]:
    """Return (minimum, maximum) office days a week, or (None, None)."""
    found: list[tuple[float, float]] = []

    if _FULL_TIME_OFFICE.search(text):
        found.append((5, 5))

    for match in _PERCENT.finditer(text):
        days = int(match.group(1)) / 20
        if 0 < days <= 5:
            found.append((days, days))

    for match in _DAYS.finditer(text):
        before = text[max(0, match.start() - 80) : match.start()]
        after = text[match.end() : match.end() + 80]
        if not (_OFFICE.search(before) or _OFFICE.search(after)):
            continue
        if _NOT_OFFICE_AFTER.search(after):
            continue
        low = _number(match.group(1))
        high = _number(match.group(2)) if match.group(2) else low
        if re.search(r"up to\s*$", before, re.I):
            low = min(low, 1)
        found.append((low, max(low, high)))

    for match in _TIMES.finditer(text):
        window = text[max(0, match.start() - 80) : match.end() + 80]
        if not _OFFICE.search(window):
            continue
        token = match.group(1).lower()
        days = 1 if token == "once" else 2 if token == "twice" else _number(token.split()[0])
        found.append((days, days))

    if not found:
        return None, None
    return max(low for low, _ in found), max(high for _, high in found)


_AMOUNT = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?([kK])?"
_NOT_BIG = r"(?!\d|[.,]\d|\s?(?:m\b|bn\b|million|billion))"
_RANGE = re.compile(
    rf"(?:£|GBP\s?){_AMOUNT}\s*(?:GBP)?\s*(?:-|–|—|to|and)\s*(?:£|GBP\s?)?{_AMOUNT}{_NOT_BIG}",
    re.I,
)
_SINGLE = re.compile(rf"(?:£|GBP\s?){_AMOUNT}{_NOT_BIG}", re.I)
_PAY_WORDS = re.compile(
    r"salary|compensation|\bpay\b|package|remuneration|per annum|per year|\bp\.?a\b"
    r"|\bbase\b|equity|bonus|\bOTE\b|\U0001F4B0",
    re.I,
)
_SINGLE_BEFORE = re.compile(r"salary|\bbase\b|compensation|\bpay\b|\bOTE\b", re.I)
_SINGLE_AFTER = re.compile(r"per annum|per year|\bbase\b|salary|\bp\.?a\b", re.I)
_NOT_PAY = re.compile(
    r"budget|raised|funding|revenue|\barr\b|portfolio|turnover|valuation|referral|allowance",
    re.I,
)


def _value(number: str, k: str | None) -> float:
    return float(number.replace(",", "")) * (1000 if k else 1)


def _plausible(value: float) -> bool:
    return 18_000 <= value <= 500_000


def salary_gbp(text: str) -> tuple[float | None, float | None]:
    """Return (minimum, maximum) annual salary in pounds stated in the text."""
    lows: list[float] = []
    highs: list[float] = []

    for match in _RANGE.finditer(text):
        low = _value(match.group(1), match.group(2))
        high = _value(match.group(3), match.group(4))
        if match.group(4) and not match.group(2) and low < 1000:
            low *= 1000
        before = text[max(0, match.start() - 90) : match.start()]
        after = text[match.end() : match.end() + 60]
        if not (_plausible(low) and _plausible(high)) or _NOT_PAY.search(before[-40:]):
            continue
        if not (_PAY_WORDS.search(before) or _PAY_WORDS.search(after)):
            continue
        lows.append(low)
        highs.append(high)

    if highs:
        return min(lows), max(highs)

    for match in _SINGLE.finditer(text):
        value = _value(match.group(1), match.group(2))
        before = text[max(0, match.start() - 40) : match.start()]
        after = text[match.end() : match.end() + 25]
        if not _plausible(value) or _NOT_PAY.search(before) or _NOT_PAY.search(after[:15]):
            continue
        if not (_SINGLE_BEFORE.search(before) or _SINGLE_AFTER.search(after)):
            continue
        if re.search(r"up to\s*$", before, re.I):
            highs.append(value)
        elif re.search(r"(?:from|starting at|minimum)\s*$", before, re.I) or after.startswith("+"):
            lows.append(value)
        else:
            lows.append(value)
            highs.append(value)

    return (min(lows) if lows else None), (max(highs) if highs else None)
