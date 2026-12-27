#!/usr/bin/env python3
"""Collect source-linked science/news leads from trusted public RSS feeds.

This is discovery, not fact verification: feed summaries are leads for a human
researcher and are never promoted directly into the video production queue.
"""
import hashlib
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

FEEDS = [
    ("NASA", "https://www.nasa.gov/rss/dyn/breaking_news.rss", {"nasa.gov"}),
    ("NOAA", "https://www.noaa.gov/rss.xml", {"noaa.gov"}),
    ("ESA", "https://www.esa.int/rssfeed/Our_Activities/Space_Science", {"esa.int"}),
]
OUT = Path("research-inbox")
MAX_PER_FEED = 8


def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\\s+", " ", unescape(value)).strip()


def get_text(node, *names):
    for name in names:
        child = node.find(name)
        if child is not None and child.text:
            return child.text.strip()
    return ""


def parse_date(value):
    if not value:
        return ""
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).isoformat()
    except Exception:
        return value


def allowed(url, domains):
    try:
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in domains)
    except Exception:
        return False


def parse_feed(source, url, domains):
    req = urllib.request.Request(url, headers={"User-Agent": "FactXGalaxyResearchScout/1.0"})
    with urllib.request.urlopen(req, timeout=20) as response:
        raw = response.read(3_000_000)
    root = ET.fromstring(raw)
    entries = root.findall(".//item")
    if not entries:
        entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")
    results = []
    for item in entries[:MAX_PER_FEED]:
        title = clean(get_text(item, "title", "{http://www.w3.org/2005/Atom}title"))
        link = get_text(item, "link")
        if not link:
            atom_link = item.find("{http://www.w3.org/2005/Atom}link")
            if atom_link is not None:
                link = atom_link.attrib.get("href", "")
        summary = clean(get_text(item, "description", "summary", "{http://www.w3.org/2005/Atom}summary",
                                 "{http://www.w3.org/2005/Atom}content"))
        published = get_text(item, "pubDate", "published", "updated",
                              "{http://www.w3.org/2005/Atom}published",
                              "{http://www.w3.org/2005/Atom}updated")
        if not title or not allowed(link, domains):
            continue
        key = hashlib.sha256(link.encode("utf-8")).hexdigest()[:12]
        results.append({
            "id": key,
            "source_name": source,
            "title": title,
            "feed_summary": summary[:1800],
            "source_url": link,
            "published": parse_date(published),
            "discovered_at": datetime.now(timezone.utc).isoformat(),
            "research_status": "needs_human_source_review",
            "note": "Lead only. Open the source, confirm the claims and context, then write a separate approved content-queue brief."
        })
    return results


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for source, url, domains in FEEDS:
        try:
            leads = parse_feed(source, url, domains)
            for lead in leads:
                path = OUT / f"{lead['id']}.json"
                if not path.exists():
                    path.write_text(json.dumps(lead, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
                    total += 1
            print(f"{source}: discovered {len(leads)} entries")
        except Exception as exc:
            print(f"{source}: feed unavailable ({type(exc).__name__}: {exc})")
    print(f"Research scout saved {total} new leads in {OUT}/; existing leads were kept.")
    if total == 0:
        print("No new leads were saved. Check feed availability or review existing inbox items.")


if __name__ == "__main__":
    main()
