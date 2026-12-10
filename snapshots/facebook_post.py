#!/usr/bin/env python3
"""
facebook_post.py — turn a Tech Snapshot issue into the Facebook Page post, and
optionally publish it through the Meta Graph API.

Usage:
    python3 snapshots/facebook_post.py snapshots/2026-12-07.html            # print post text
    python3 snapshots/facebook_post.py snapshots/2026-12-07.html --out post.txt
    FB_PAGE_ID=... FB_PAGE_TOKEN=... python3 snapshots/facebook_post.py snapshots/2026-12-07.html --publish

Dependencies: Python 3.9+ standard library only. Network only with --publish.

Secrets: FB_PAGE_TOKEN is a Page access token with pages_manage_posts and
pages_read_engagement, from a Meta app you own. Keep it in a GitHub Actions
secret or your shell env. Never commit it. If you use Windsor.ai or the
built-in browser to post instead, run without --publish and paste the text.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

SITE = "https://missionstack1.github.io/snapshots"
ACADEMY = "https://missionstack.madethis.app/academy"
HASHTAGS = "#cybersecurity #technews #nvidia #drones #spacetech #MissionStack"
MAX_CHARS = 1600


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def first_sentences(text: str, n: int) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(parts[:n])


def build(doc: str, file_name: str) -> str:
    kicker = [strip_tags(x) for x in re.findall(r"<span>(.*?)</span>", re.search(r'<div class="kicker">(.*?)</div>', doc, re.S).group(1), re.S)]
    issue = next(s for s in kicker if s.startswith("Issue"))
    window = re.search(r"Window covered:\s*(.*?)\.", strip_tags(doc)).group(1)

    lede = re.search(r'<section class="card lede".*?</section>', doc, re.S).group(0)
    big_title = strip_tags(re.search(r"<h3>(.*?)</h3>", lede, re.S).group(1))
    big_para = strip_tags(re.findall(r"<p>(.*?)</p>", lede, re.S)[0])
    big = f"THE BIG ONE: {big_title} {first_sentences(big_para, 2)}"

    def h3s(section_id: str) -> list[str]:
        sec = re.search(rf'aria-labelledby="{section_id}".*?</section>', doc, re.S).group(0)
        return [strip_tags(h) for h in re.findall(r"<h3>(.*?)</h3>", sec, re.S)]

    bullets = h3s("s3")[:3] + h3s("s4")[:2] + h3s("s2")[:2]     # shortfalls, geopolitics, advancements
    tally = re.search(r"Running tally across (\w+) issues:\s*([^<.]*)", doc)
    tally = f"{tally.group(2).strip()} across {tally.group(1)} issues." if tally else ""
    mission = strip_tags(re.search(r'aria-labelledby="s7".*?<h3>(.*?)</h3>', doc, re.S).group(1))
    mission = mission.replace("This week's path: ", "")
    n_sources = len(re.findall(r"<li><a href=", re.search(r'class="card sources".*?</section>', doc, re.S).group(0)))

    lines = [
        f"MISSIONSTACK TECH SNAPSHOT // {issue} // Week of {window}",
        "",
        big,
        "",
        "WHAT ELSE MOVED:",
        *[f"• {b}" for b in bullets],
        "",
        f"FORECAST SCORECARD: {tally}" if tally else "",
        "",
        f"YOUR MISSION THIS WEEK: {mission}. Lesson 1 is free.",
        f"→ {ACADEMY}",
        "",
        f"Full issue with {n_sources} linked sources: {SITE}/{file_name}",
        "",
        HASHTAGS,
    ]
    text = "\n".join(l for l in lines if l is not None)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Trim bullets from the end until it fits.
    while len(text) > MAX_CHARS and "• " in text:
        idx = text.rfind("\n• ")
        end = text.find("\n", idx + 1)
        text = text[:idx] + text[end:]
    return text


def publish(text: str) -> dict:
    page_id = os.environ["FB_PAGE_ID"]
    token = os.environ["FB_PAGE_TOKEN"]
    data = urllib.parse.urlencode({"message": text, "access_token": token}).encode()
    req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{page_id}/feed", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    text = build(a.html.read_text(encoding="utf-8"), a.html.name)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    print(text)
    print(f"\n[{len(text)} chars]", file=sys.stderr)
    if a.publish:
        if not (os.environ.get("FB_PAGE_ID") and os.environ.get("FB_PAGE_TOKEN")):
            print("FB_PAGE_ID and FB_PAGE_TOKEN must be set to publish", file=sys.stderr)
            return 2
        print(json.dumps(publish(text)), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
