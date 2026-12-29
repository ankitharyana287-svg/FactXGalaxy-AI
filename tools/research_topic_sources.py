#!/usr/bin/env python3
"""Find topic-specific allowlisted reporting for drafts that only cite trend videos.

GDELT is used only to discover candidate pages. It is not evidence or fact-checking.
"""
import hashlib, json, re, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

DRAFTS = Path("research-drafts")
INBOX = Path("research-inbox")
ALLOWED = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "theguardian.com",
    "nature.com", "science.org", "sciencemag.org", "technologyreview.com",
    "arstechnica.com", "phys.org", "livescience.com", "space.com",
    "scientificamerican.com", "newscientist.com", "sciencedaily.com",
    "nasa.gov", "noaa.gov", "esa.int", "nist.gov", "nsf.gov", "usgs.gov",
    "data.gov", "who.int", "cdc.gov", "ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov"
}
STOP = set("about after again also among because being could first from have into more most other over same some than that their there these this those through under using what when where which while with would your does did can will from into have been were they them this that".split())

def allowed(url):
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in ALLOWED)

def terms(value):
    return [w for w in re.findall(r"[a-z][a-z0-9-]{2,}", str(value or "").lower()) if w not in STOP and not w.isdigit()]

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "FactXGalaxyTopicResearch/1.0"})
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.loads(response.read(1_500_000).decode("utf-8", "replace"))

def main():
    DRAFTS.mkdir(parents=True, exist_ok=True); INBOX.mkdir(parents=True, exist_ok=True)
    seen = set()
    for p in INBOX.glob("*.json"):
        try: seen.add(json.loads(p.read_text(encoding="utf-8")).get("source_url", ""))
        except Exception: pass
    saved = 0
    recent = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:15]
    for path in recent:
        try:
            draft = json.loads(path.read_text(encoding="utf-8"))
            title = draft.get("source_title") or draft.get("trend_reference_title") or draft.get("title", "")
            claims = draft.get("claims_to_check", [])
            query_terms = terms(title + " " + " ".join(str(x) for x in claims[:3]))
            # Keep query narrow enough for GDELT relevance; use highest-signal terms.
            query_terms = list(dict.fromkeys(query_terms))[:8]
            if len(query_terms) < 2: continue
            query = " ".join(query_terms[:6])
            params = urllib.parse.urlencode({
                "query": query, "mode": "ArtList", "format": "json",
                "maxrecords": 12, "timespan": "30d", "sort": "HybridRel"
            })
            try:
                data = get_json("https://api.gdeltproject.org/api/v2/doc/doc?" + params)
            except Exception as exc:
                print("Topic source discovery unavailable:", path.name, type(exc).__name__)
                continue
            for item in data.get("articles", []):
                url = item.get("url", "")
                found_title = re.sub(r"\\s+", " ", item.get("title", "")).strip()
                if not found_title or not allowed(url) or url in seen: continue
                overlap = len(set(query_terms) & set(terms(found_title)))
                if overlap < 2: continue
                host = (urlparse(url).hostname or "").lower()
                ident = hashlib.sha256(url.encode()).hexdigest()[:12]
                record = {
                    "id": ident, "source_name": host, "title": found_title,
                    "feed_summary": "", "source_url": url,
                    "published": item.get("seendate", ""),
                    "publisher_domain": host, "discovery_quality": "topic_specific_gdelt_candidate",
                    "related_draft": path.name, "topic_overlap": overlap,
                    "discovered_at": datetime.now(timezone.utc).isoformat(),
                    "research_status": "needs_human_source_review",
                    "note": "Topic-specific GDELT result; discovery only, not evidence. Publisher text and exact claim passages must be checked."
                }
                (INBOX / (ident + ".json")).write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
                seen.add(url); saved += 1
        except Exception as exc:
            print("Topic discovery failed:", path.name, str(exc)[:160])
        time.sleep(0.3)
    print("Topic-specific research discovery saved", saved, "allowlisted candidates.")

if __name__ == "__main__":
    main()
