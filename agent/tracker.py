"""Read company and title pairs from the Application Tracker. Never writes."""
from __future__ import annotations

import json
import os
from pathlib import Path

import requests

from .dedupe import role_key


class TrackerUnavailable(Exception):
    pass


def keys_from_file(path: Path) -> set[str]:
    """A JSON list of [company, title] pairs, for dry runs on your own computer."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {role_key(company, title) for company, title in rows}


def keys_from_sheet() -> set[str]:
    url = os.environ.get("GOOGLE_SHEETS_WEBHOOK_URL")
    token = os.environ.get("TRACKER_READ_TOKEN")
    if not url or not token:
        raise TrackerUnavailable("webhook URL or TRACKER_READ_TOKEN is not set")
    try:
        # The old script would append a blank row if sent an unknown request,
        # so check it has been updated before sending anything.
        health = requests.get(url, timeout=30).json()
        if health.get("version", 0) < 2:
            raise TrackerUnavailable("the Apps Script has not been updated yet")
        body = requests.post(
            url, json={"action": "list_tracker", "token": token}, timeout=60
        ).json()
    except (requests.RequestException, ValueError) as exc:
        # The message of a requests error contains the URL, which is a secret.
        raise TrackerUnavailable(type(exc).__name__) from None
    if not body.get("success"):
        raise TrackerUnavailable(str(body.get("error", "request refused")))
    return {role_key(company, title) for company, title in body["rows"]}
