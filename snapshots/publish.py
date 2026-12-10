#!/usr/bin/env python3
"""
publish.py — add a MissionStack Tech Snapshot issue to the GitHub Pages site.

Usage:
    python3 snapshots/publish.py path/to/snapshot-YYYY-MM-DD.html [--commit] [--push] [--dry-run]

What it does:
    1. Reads the issue HTML and extracts: issue number, Monday date, headline
       (the 01 THE BIG ONE title), summary (the masthead dek), and topics.
    2. Copies the file to snapshots/YYYY-MM-DD.html (overwrites same date).
    3. Inserts or replaces the entry in snapshots/manifest.json (newest first).
    4. Validates the manifest. With --commit it commits; with --push it pushes.

Dependencies: Python 3.9+ standard library only. git on PATH for --commit/--push.
Run from anywhere; paths resolve relative to this file.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .../snapshots
REPO = HERE.parent
MANIFEST = HERE / "manifest.json"

# Section heading -> manifest topic label. Order here is the order in the manifest.
TOPIC_RULES = [
    ("AI & chips",        re.compile(r"\b(AI|chip|Nvidia|AMD|TSMC|GPU|model|LLM|Anthropic|OpenAI)\b", re.I)),
    ("Space",             re.compile(r"\b(SpaceX|Starship|Falcon|Vulcan|ULA|satellite|NRO|Space Force|launch|orbit|New Glenn)\b", re.I)),
    ("Cyber",             re.compile(r"\b(CVE|breach|ransomware|patch|zero-day|exploit|malware|encryption|NSA|CISA)\b", re.I)),
    ("Drones",            re.compile(r"\b(drone|UAS|BVLOS|Part 108|counter-UAS|FPV|interceptor)\b", re.I)),
    ("Geopolitics",       re.compile(r"\b(export control|sanction|Pentagon|contract|BIS|Senate|Congress|Ukraine|Iran|China|NATO)\b", re.I)),
    ("Markets & crypto",  re.compile(r"\b(Bitcoin|crypto|Nasdaq|S&amp;P|Fed|Treasury|stablecoin|ETF|SEC|CFTC)\b", re.I)),
    ("Consumer & gaming", re.compile(r"\b(Nintendo|PlayStation|Xbox|Steam|Switch|Game Awards|GTA|Apple)\b", re.I)),
    ("Hardware",          re.compile(r"\b(DDR5|DRAM|HBM|memory|CPU|Ryzen|Intel|RAM)\b", re.I)),
]

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"], 1)}


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def extract(doc: str) -> dict:
    """Pull the manifest fields out of an issue's HTML. Raises on anything missing."""
    kicker = re.findall(r'<div class="kicker">(.*?)</div>', doc, re.S)
    if not kicker:
        raise ValueError("no .kicker block; is this a Tech Snapshot issue?")
    spans = [strip_tags(x) for x in re.findall(r"<span>(.*?)</span>", kicker[0], re.S)]
    issue = next((int(m.group(1)) for s in spans if (m := re.match(r"Issue\s+(\d+)", s))), None)
    dt = None
    for s in spans:
        m = re.match(r"\w+,\s+(\w+)\s+(\d{1,2}),\s+(\d{4})", s)   # "Monday, December 7, 2026"
        if m:
            dt = date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    if issue is None or dt is None:
        raise ValueError(f"could not read issue number/date from kicker: {spans}")

    big = re.search(r'<section class="card lede".*?<h3>(.*?)</h3>', doc, re.S)
    title = strip_tags(big.group(1)) if big else ""
    dek = re.search(r'<p class="dek">(.*?)</p>', doc, re.S)
    summary = strip_tags(dek.group(1)) if dek else ""
    # Drop the boilerplate opener and the "Plain language..." closer so the summary is just the news.
    summary = re.sub(r"^The week in the whole stack.*?\.\s*", "", summary)
    summary = re.sub(r"\s*Plain language, every acronym.*$", "", summary)
    summary = re.sub(r"\(There was no issue.*?\)\s*", "", summary)
    summary = re.sub(r"^Window covered:.*?\d{4}\.\s*", "", summary)

    body = strip_tags(doc)
    topics = [name for name, rx in TOPIC_RULES if rx.search(body)]
    if not title or not summary:
        raise ValueError("missing Big One title or masthead dek")
    return {
        "issue": issue,
        "date": dt.isoformat(),
        "title": title,
        "summary": summary,
        "topics": topics,
        "file": f"{dt.isoformat()}.html",
    }


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        "title": "MissionStack Academy: Tech Snapshot",
        "home": "https://missionstack1.github.io/snapshots/",
        "schedule": "Mondays at 05:40 America/Chicago",
        "issues": [],
    }


def validate(man: dict) -> list[str]:
    errs = []
    seen_dates, seen_issues = set(), set()
    for e in man.get("issues", []):
        for k in ("issue", "date", "title", "summary", "topics", "file"):
            if k not in e:
                errs.append(f"issue {e.get('issue')}: missing key {k}")
        if e["date"] in seen_dates:
            errs.append(f"duplicate date {e['date']}")
        if e["issue"] in seen_issues:
            errs.append(f"duplicate issue number {e['issue']}")
        seen_dates.add(e["date"]); seen_issues.add(e["issue"])
        if not (HERE / e["file"]).exists():
            errs.append(f"issue {e['issue']}: file {e['file']} not in snapshots/")
    dates = [e["date"] for e in man.get("issues", [])]
    if dates != sorted(dates, reverse=True):
        errs.append("issues are not newest-first")
    return errs


def git(*args: str) -> None:
    subprocess.run(["git", *args], cwd=REPO, check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html", type=Path)
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    doc = a.html.read_text(encoding="utf-8")
    entry = extract(doc)
    man = load_manifest()
    man["issues"] = [e for e in man["issues"] if e["date"] != entry["date"]]
    man["issues"].insert(0, entry)
    man["issues"].sort(key=lambda e: e["date"], reverse=True)

    print(json.dumps(entry, indent=2))
    if a.dry_run:
        print("dry run: nothing written")
        return 0

    dest = HERE / entry["file"]
    if a.html.resolve() != dest.resolve():
        shutil.copyfile(a.html, dest)
    MANIFEST.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    errs = validate(man)
    if errs:
        print("MANIFEST INVALID:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 1
    print(f"wrote {dest.relative_to(REPO)} and updated manifest ({len(man['issues'])} issues)")

    if a.commit or a.push:
        git("add", str(dest.relative_to(REPO)), str(MANIFEST.relative_to(REPO)))
        git("commit", "-m", f"Tech Snapshot Issue {entry['issue']:02d}, {entry['date']}")
    if a.push:
        git("push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
