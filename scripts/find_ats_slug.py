"""Find a company's job board from its careers page.

Usage: python scripts/find_ats_slug.py https://example.com/careers "Example"

It prints the line to paste into config/companies.yaml. It never edits the file.
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.discover import links_in, probe, slug_candidates  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    url = sys.argv[1]
    host = urlparse(url).netloc.removeprefix("www.").removeprefix("careers.").removeprefix("jobs.")
    name = sys.argv[2] if len(sys.argv) > 2 else host.split(".")[0].title()

    found = links_in(url)
    if not found:
        try:
            page = requests.get(url, headers={"User-Agent": "job-board-reader"}, timeout=30)
            found = links_in(f"{page.url}\n{page.text}")
        except requests.RequestException as exc:
            print(f"Could not open the page: {type(exc).__name__}")
    guessed = not found
    if guessed:
        found = [(ats, s, None) for s in slug_candidates(name) for ats in ("greenhouse", "lever", "ashby")]

    for ats, slug, region in found:
        result = probe(ats, slug, region)
        if not result:
            continue
        extra = f", region: {region}" if region else ""
        print(f"  - {{name: \"{name}\", ats: {ats}, slug: \"{slug}\"{extra}}}")
        print(f"    {result['jobs']} open jobs, {result['uk']} in the UK.")
        if guessed:
            print("    The slug was guessed from the name. Check it is the right company.")
        return 0

    print("No Greenhouse, Lever or Ashby board found.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
