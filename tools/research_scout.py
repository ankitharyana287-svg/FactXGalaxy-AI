#!/usr/bin/env python3
"""Collect source-linked science/news leads from trusted public RSS feeds.

This is discovery, not fact verification: feed summaries are leads for a human
researcher and are never promoted directly into the video production queue.
"""
import hashlib
import json
import re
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
    ("MIT Technology Review", "https://www.technologyreview.com/feed/", {"technologyreview.com"}),
    ("Nature", "https://www.nature.com/subjects/science.rss", {"nature.com"}),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml", {"sciencedaily.com"}),
]
OUT = Path("research-inbox")
MAX_PER_FEED = 12
MAX_AGE_DAYS = 30


def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", unescape(value)).strip()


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
        published_at = parse_date(published)
        try:
            age_days = (datetime.now(timezone.utc) - datetime.fromisoformat(published_at.replace("Z", "+00:00"))).total_seconds() / 86400
            if age_days > MAX_AGE_DAYS:
                continue
        except Exception:
            age_days = None
        key = hashlib.sha256(link.encode("utf-8")).hexdigest()[:12]
        results.append({
            "id": key,
            "source_name": source,
            "title": title,
            "feed_summary": summary[:1800],
            "source_url": link,
            "published": published_at,
            "age_days_at_discovery": round(age_days, 1) if age_days is not None else None,
            "publisher_domain": (urlparse(link).hostname or "").lower(),
            "discovery_quality": "recent_source_linked_lead",
            "discovered_at": datetime.now(timezone.utc).isoformat(),
            "research_status": "needs_human_source_review",
            "note": "Lead only. Open the source, confirm the claims and context, then write a separate approved content-queue brief."
        })
    return results


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    seen_titles = set()
    for old_path in OUT.glob("*.json"):
        try:
            old = json.loads(old_path.read_text(encoding="utf-8"))
            key = re.sub(r"[^a-z0-9]+", "", str(old.get("title", "")).lower())
            if key: seen_titles.add(key)
        except Exception:
            continue
    for source, url, domains in FEEDS:
        try:
            leads = parse_feed(source, url, domains)
            for lead in leads:
                title_key = re.sub(r"[^a-z0-9]+", "", lead["title"].lower())
                if title_key in seen_titles:
                    continue
                path = OUT / f"{lead['id']}.json"
                if not path.exists():
                    path.write_text(json.dumps(lead, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    total += 1
                    seen_titles.add(title_key)
            print(f"{source}: discovered {len(leads)} entries")
        except Exception as exc:
            print(f"{source}: feed unavailable ({type(exc).__name__}: {exc})")
    print(f"Research scout saved {total} new leads in {OUT}/; existing leads were kept.")
    if total == 0:
        print("No new leads were saved. Check feed availability or review existing inbox items.")


if __name__ == "__main__":
    main()
