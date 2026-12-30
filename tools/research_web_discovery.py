#!/usr/bin/env python3
"""Discover additional recent science/technology reporting via the public GDELT DOC API.

GDELT is a discovery index, not an authority or a fact checker. Results are
restricted to an explicit publisher allowlist before they enter the research inbox.
"""
import hashlib, html, json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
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
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return json.loads(response.read(2_000_000).decode("utf-8", errors="replace"))
        except Exception as exc:
            last = exc
            if attempt < 1:
                time.sleep(2 ** attempt)
    raise last

def bing_articles(query):
    """Return direct allow-listed publisher URLs from Bing News RSS."""
    params = urllib.parse.urlencode({"q": query, "format": "rss", "setlang": "en-US"})
    req = urllib.request.Request(
        "https://www.bing.com/news/search?" + params,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/122 Safari/537.36 FactXGalaxyDiscovery/2.0",
            "Accept": "application/rss+xml, application/xml, */*",
            "Accept-Language": "en-US,en;q=0.9"
        }
    )
    with urllib.request.urlopen(req, timeout=12) as response:
        root = ET.fromstring(response.read(1_500_000))
    rows = []
    for item in root.findall(".//item")[:15]:
        title = html.unescape((item.findtext("title") or "").strip())
        url = html.unescape((item.findtext("link") or "").strip())
        if title and url.startswith("https://") and allowed(url):
            rows.append({
                "title": title, "url": url,
                "published": item.findtext("pubDate") or ""
            })
    return rows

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
        items = []
        try:
            items = bing_articles(query)
            print("Bing RSS direct publisher leads:", query, len(items))
        except Exception as exc:
            print("Bing RSS unavailable:", query, type(exc).__name__, str(exc)[:160])
        # GDELT remains a secondary fallback, not a single point of failure.
        if len(items) < 3:
            params = urllib.parse.urlencode({
                "query": query, "mode": "ArtList", "format": "json",
                "maxrecords": 15, "timespan": "7d", "sort": "HybridRel"
            })
            try:
                data = get_json("https://api.gdeltproject.org/api/v2/doc/doc?" + params)
                for item in data.get("articles", []):
                    url = item.get("url", "")
                    title = re.sub(r"\\s+", " ", item.get("title", "")).strip()
                    if title and allowed(url):
                        items.append({
                            "title": title, "url": url,
                            "published": item.get("seendate", "")
                        })
            except Exception as exc:
                print("GDELT fallback unavailable:", query, type(exc).__name__, str(exc)[:160])
        for item in items:
            url = item["url"]
            title = item["title"]
            if url in seen:
                continue
            domain = (urlparse(url).hostname or "").lower()
            stamp = item.get("published", "")
            ident = hashlib.sha256(url.encode()).hexdigest()[:12]
            record = {
                "id": ident, "source_name": domain, "title": title,
                "feed_summary": "", "source_url": url,
                "published": stamp, "publisher_domain": domain,
                "discovery_quality": "direct_publisher_rss_or_gdelt_lead",
                "discovered_at": datetime.now(timezone.utc).isoformat(),
                "research_status": "needs_human_source_review",
                "note": "Discovery result only. Fetch the original publisher page and verify each claim against exact passages."
            }
            (OUT / (ident + ".json")).write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
            seen.add(url)
            saved += 1
    print("GDELT discovery saved", saved, "allowlisted recent publisher leads.")

if __name__ == "__main__":
    main()
