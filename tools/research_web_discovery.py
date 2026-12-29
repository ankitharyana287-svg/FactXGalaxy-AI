#!/usr/bin/env python3
"""Discover additional recent science/technology reporting via the public GDELT DOC API.

GDELT is a discovery index, not an authority or a fact checker. Results are
restricted to an explicit publisher allowlist before they enter the research inbox.
"""
import hashlib, json, re, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

OUT = Path("research-inbox")
ALLOWED = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "theguardian.com",
    "nature.com", "science.org", "sciencemag.org", "technologyreview.com",
    "arstechnica.com", "phys.org", "livescience.com", "space.com",
    "scientificamerican.com", "newscientist.com", "sciencedaily.com",
    "nasa.gov", "noaa.gov", "esa.int"
}
QUERIES = [
    '"artificial intelligence" technology',
    'space science discovery',
    'climate science research',
    'robotics technology breakthrough',
    'physics science discovery',
    'biology scientific research'
]
MAX_AGE_DAYS = 7

def allowed(url):
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in ALLOWED)

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "FactXGalaxyResearchDiscovery/1.0"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                return json.loads(response.read(2_000_000).decode("utf-8", errors="replace"))
        except Exception as exc:
            last = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise last

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    seen = set()
    for p in OUT.glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            seen.add(d.get("source_url", ""))
        except Exception:
            pass
    saved = 0
    for query in QUERIES:
        params = urllib.parse.urlencode({
            "query": query, "mode": "ArtList", "format": "json",
            "maxrecords": 50, "timespan": "7d", "sort": "HybridRel"
        })
        try:
            data = get_json("https://api.gdeltproject.org/api/v2/doc/doc?" + params)
            for item in data.get("articles", []):
                url = item.get("url", "")
                title = re.sub(r"\\s+", " ", item.get("title", "")).strip()
                if not title or not allowed(url) or url in seen:
                    continue
                domain = (urlparse(url).hostname or "").lower()
                stamp = item.get("seendate", "")
                ident = hashlib.sha256(url.encode()).hexdigest()[:12]
                record = {
                    "id": ident, "source_name": domain, "title": title,
                    "feed_summary": "", "source_url": url,
                    "published": stamp, "publisher_domain": domain,
                    "discovery_quality": "gdelt_recent_web_discovery",
                    "discovered_at": datetime.now(timezone.utc).isoformat(),
                    "research_status": "needs_human_source_review",
                    "note": "GDELT discovery result only. Open the publisher page and verify its content."
                }
                (OUT / (ident + ".json")).write_text(
                    json.dumps(record, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
                seen.add(url); saved += 1
        except Exception as exc:
            print("GDELT query unavailable:", query, type(exc).__name__, str(exc)[:180])
    print("GDELT discovery saved", saved, "allowlisted recent publisher leads.")

if __name__ == "__main__":
    main()
