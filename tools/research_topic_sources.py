#!/usr/bin/env python3
"""Discover topic-specific reporting from GDELT and Google News RSS.

Search results are leads only. Publisher excerpts are not treated as complete
articles; claim support requires exact matching text and human verification.
"""
import hashlib
import html
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from research_priority import prioritize

DRAFTS = Path("research-drafts")
INBOX = Path("research-inbox")
ALLOWED = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "theguardian.com",
    "nature.com", "science.org", "sciencemag.org", "technologyreview.com", "fda.gov", "usda.gov", "fsis.usda.gov", "vt.edu", "cfs.gov.hk", "epa.gov",
    "arstechnica.com", "phys.org", "livescience.com", "space.com",
    "scientificamerican.com", "newscientist.com", "sciencedaily.com",
    "nasa.gov", "noaa.gov", "esa.int", "nist.gov", "nsf.gov", "usgs.gov",
    "data.gov", "who.int", "cdc.gov", "ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov",
    "japan.travel", "jreast.co.jp", "jr-central.co.jp", "mhlw.go.jp", "mlit.go.jp", "oecd.org", "imo.org", "psu.edu", "loc.gov", "ccohs.ca"
}
STOP = set("about after again also among because being could first from have into more most other over same some than that their there these this those through under using what when where which while with would your does did can will from into have been were they them japan ke yeh jo sirf wahi wahan waha kya kaise ajeeb rules hain hai tha thi aur par mein me par se ek ek air invisible gas gases science scientific facts fact amazing explained video videos short shorts world new study research technology latest how what".split())

def publisher_domain(url):
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    for d in ALLOWED:
        if host == d or host.endswith("." + d):
            return d
    return ""

def terms(value):
    return [w for w in re.findall(r"[a-z][a-z0-9-]{2,}", str(value or "").lower())
            if w not in STOP and not w.isdigit()]

def get_text(url, limit=1_500_000):
    """Fetch discovery feeds with browser-like headers and bounded retries."""
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/122 Safari/537.36 FactXGalaxyResearch/2.0",
        "Accept": "application/rss+xml, application/atom+xml, application/json, text/html, */*",
        "Accept-Language": "en-US,en;q=0.9"
    }
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as response:
                return response.read(limit)
        except Exception as exc:
            last = exc
            if attempt < 1:
                time.sleep(1)
    raise last

def get_gdelt(query):
    params = urllib.parse.urlencode({
        "query": query, "mode": "ArtList", "format": "json",
        "maxrecords": 10, "timespan": "30d", "sort": "HybridRel"
    })
    return json.loads(get_text("https://api.gdeltproject.org/api/v2/doc/doc?" + params).decode("utf-8", "replace"))

def get_bing_news(query):
    """Bing RSS provides direct publisher URLs that can be fetched and audited."""
    params = urllib.parse.urlencode({"q": query, "format": "rss", "setlang": "en-US"})
    raw = get_text("https://www.bing.com/news/search?" + params)
    root = ET.fromstring(raw)
    rows = []
    for item in root.findall(".//item")[:15]:
        title = html.unescape((item.findtext("title") or "").strip())
        link = html.unescape((item.findtext("link") or "").strip())
        summary = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        summary = re.sub(r"\s+", " ", html.unescape(summary)).strip()
        host = publisher_domain(link)
        if title and link.startswith("https://") and host:
            rows.append({
                "title": title, "url": link, "summary": summary[:1400],
                "publisher_domain": host, "source_name": host,
                "published": item.findtext("pubDate") or ""
            })
    return rows

def get_google_news(query):
    params = urllib.parse.urlencode({
        "q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"
    })
    raw = get_text("https://news.google.com/rss/search?" + params)
    root = ET.fromstring(raw)
    rows = []
    for item in root.findall(".//item")[:10]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        summary = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        summary = re.sub(r"\s+", " ", summary).strip()
        source = item.find("source")
        source_url = source.attrib.get("url", "") if source is not None else ""
        host = publisher_domain(source_url)
        if title and link.startswith("https://news.google.com/rss/articles/") and host:
            rows.append({
                "title": title, "url": link, "summary": summary[:1400],
                "publisher_domain": host,
                "source_name": (source.text or host).strip() if source is not None else host,
                "published": item.findtext("pubDate") or ""
            })
    return rows

def save_candidate(item, related_draft, overlap, seen, target_claim=""):
    url = item.get("url") or item.get("source_url", "")
    title = re.sub(r"\s+", " ", item.get("title", "")).strip()
    host = item.get("publisher_domain") or publisher_domain(url)
    if not title or not url or not host:
        return False
    ident = hashlib.sha256(url.encode()).hexdigest()[:12]
    target_path = INBOX / (ident + ".json")
    if url in seen:
        # Preserve claim provenance when one page is discovered by multiple searches.
        try:
            existing = json.loads(target_path.read_text(encoding="utf-8"))
            claims = existing.setdefault("target_claims", [])
            if target_claim and target_claim not in claims:
                claims.append(target_claim)
                target_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        return False
    record = {
        "id": ident, "source_name": item.get("source_name", host),
        "title": title, "feed_summary": item.get("summary") or item.get("feed_summary", ""),
        "source_url": url, "published": item.get("published", ""),
        "publisher_domain": host, "source_type": item.get("source_type", "independent_publisher_article"),
        "discovery_quality": "claim_specific_candidate" if target_claim else "topic_specific_candidate",
        "related_draft": related_draft, "topic_overlap": overlap,
        "target_claims": [target_claim] if target_claim else [],
        "discovered_at": datetime.now(timezone.utc).isoformat(),
        "research_status": "needs_human_source_review",
        "note": "Discovery lead only. RSS text is an excerpt, not a complete article. Fetch the original publisher page and verify exact claim-specific passages."
    }
    target_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    seen.add(url)
    return True
def add_official_topic_sources(draft, path, seen):
    """Seed authoritative sources for clearly identified topic families; leads are not proof."""
    context = " ".join([
        str(draft.get("title", "")),
        " ".join(str(x) for x in (draft.get("key_points") or [])),
        " ".join(str(x) for x in (draft.get("claims_to_check") or []))
    ]).lower()
    official = []
    maritime_terms = ("cargo ship", "cargo ships", "ballast", "ship stability", "ship navigation", "merchant ship")
    japan_terms = ("japan", "japanese", "public transport", "rail etiquette", "phone calls", "mobile phone", "driverless", "autonomous", "working hours")
    microwave_terms = ("microwave", "magnetron", "microwave oven", "microwave heating", "microwave food")
    if any(term in context for term in microwave_terms):
        official.extend([
            ("FDA — Microwave Ovens: Cooking with Microwaves", "https://www.fda.gov/radiation-emitting-products/resources-you-radiation-emitting-products/microwave-ovens", "fda.gov", "U.S. Food and Drug Administration"),
            ("USDA FSIS — Cooking with Microwave Ovens", "https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/cooking-microwave-ovens", "fsis.usda.gov", "USDA Food Safety and Inspection Service"),
            ("Virginia Tech — How is Microwave Technology Used to Process Foods?", "https://www.pubs.ext.vt.edu/content/pubs_ext_vt_edu/en/FST/FST-324/FST-324.html", "vt.edu", "Virginia Cooperative Extension at Virginia Tech")
        ])
    if any(term in context for term in maritime_terms):
        official.extend([
            ("IMO Ballast Water Management", "https://www.imo.org/en/ourwork/environment/pages/ballastwatermanagement.aspx", "imo.org", "International Maritime Organization"),
            ("IMO Ship Design and Stability", "https://www.imo.org/en/ourwork/safety/pages/shipdesignandstability-default.aspx", "imo.org", "International Maritime Organization"),
            ("IMO Safety of Navigation", "https://www.imo.org/en/ourwork/safety/pages/navigationdefault.aspx", "imo.org", "International Maritime Organization"),
            ("IMO SOLAS Convention", "https://www.imo.org/en/about/conventions/pages/international-convention-for-the-safety-of-life-at-sea-(solas),-1974.aspx", "imo.org", "International Maritime Organization")
        ])
    if any(term in context for term in japan_terms):
        official.extend([
            ("Japan National Tourism Organization — How to travel by train and bus in Japan", "https://www.japan.travel/en/guide/how-to-travel-by-train-and-bus-in-japan/", "japan.travel", "Japan National Tourism Organization"),
            ("JR Central — Shinkansen Mobile Phone Guidance", "https://global.jr-central.co.jp/en/goldenroute/shinkansen/", "jr-central.co.jp", "Central Japan Railway Company")
        ])
    count = 0
    for title, url, host, source_name in official:
        if save_candidate({
            "title": title, "url": url, "publisher_domain": host,
            "source_name": source_name,
            "source_type": "official_primary_source",
            "summary": "Official source candidate. Fetch the full page and check exact passages against individual claims; discovery is not verification."
        }, path.name, 3, seen):
            count += 1
    return count

def main():
    DRAFTS.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(parents=True, exist_ok=True)
    seen = set()
    for p in INBOX.glob("*.json"):
        try:
            seen.add(json.loads(p.read_text(encoding="utf-8")).get("source_url", ""))
        except Exception:
            pass
    saved = 0
    diagnostics = []
    recent = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:1]
    # Always include drafts explicitly queued for a focused evidence audit.
    priority = []
    for candidate in DRAFTS.glob("*.json"):
        try:
            if json.loads(candidate.read_text(encoding="utf-8")).get("force_research_review"):
                priority.append(candidate)
        except Exception:
            pass
    priority = prioritize(priority)
    recent = list(dict.fromkeys(priority + recent))[:1]
    for path in recent:
        try:
            draft = json.loads(path.read_text(encoding="utf-8"))
            title = draft.get("source_title") or draft.get("trend_reference_title") or draft.get("title", "")
            claims = draft.get("claims_to_check", [])
            key_points = draft.get("key_points", [])
            # Prefer claim/key-point terminology over promotional trend-title words.
            # This makes queries about "fractional distillation nitrogen oxygen"
            # rather than generic terms such as "amazing science facts".
            focused_context = " ".join([
                " ".join(str(x) for x in key_points[:5]),
                " ".join(str(x) for x in claims[:3]),
                str(draft.get("source_title", "")),
                str(title), str(draft.get("trend_reference_title", ""))
            ])
            query_terms = list(dict.fromkeys(terms(focused_context)))[:10]
            official_seeded = add_official_topic_sources(draft, path, seen)
            if len(query_terms) < 2:
                continue
            query = " ".join(query_terms[:8])
            found = []
            gdelt_total = 0
            gdelt_allowed = 0
            rss_total = 0
            bing_total = 0
            try:
                gdelt = get_gdelt(query)
                gdelt_total = len(gdelt.get("articles", []))
                for item in gdelt.get("articles", []):
                    url = item.get("url", "")
                    host = publisher_domain(url)
                    found_title = item.get("title", "")
                    if host and found_title:
                        gdelt_allowed += 1
                        found.append({
                            "title": found_title, "url": url, "publisher_domain": host,
                            "source_name": host, "published": item.get("seendate", "")
                        })
            except Exception as exc:
                print("GDELT discovery unavailable:", path.name, type(exc).__name__)
            # Prefer direct publisher URLs from Bing RSS. Google News links may be wrappers.
            if len(found) < 5:
                try:
                    bing_rows = get_bing_news(query)
                    bing_total = len(bing_rows)
                    found.extend(bing_rows)
                except Exception as exc:
                    print("Bing News RSS discovery unavailable:", path.name, type(exc).__name__, str(exc)[:160])
            if len(found) < 5:
                try:
                    rss_rows = get_google_news(query)
                    rss_total = len(rss_rows)
                    # Only accept direct allow-listed publisher URLs, never Google wrappers.
                    found.extend(row for row in rss_rows if publisher_domain(row.get("url", "")))
                except Exception as exc:
                    print("Google News RSS discovery unavailable:", path.name, type(exc).__name__, str(exc)[:160])
            saved_for_draft = 0
            rejected_overlap = 0
            for item in found:
                overlap = len(set(query_terms) & set(terms(item.get("title", "") + " " + item.get("summary", ""))))
                # Require more than a single generic keyword; one-word matches
                # previously admitted unrelated articles into the review queue.
                if overlap >= 2 and save_candidate(item, path.name, overlap, seen):
                    saved += 1
                    saved_for_draft += 1
                elif overlap < 1:
                    rejected_overlap += 1
            # Search each atomic claim independently; broad topic queries are
            # useful for discovery but often return pages that cannot prove a claim.
            claim_searches = []
            for claim in claims[:3]:
                claim_terms = list(dict.fromkeys(terms(claim)))
                if len(claim_terms) < 2:
                    continue
                claim_query = " ".join(claim_terms[:8])
                claim_rows = []
                try:
                    claim_rows = get_bing_news(claim_query)
                except Exception as exc:
                    print("Claim-specific Bing discovery unavailable:", path.name, type(exc).__name__, str(exc)[:120])
                if len(claim_rows) < 3:
                    try:
                        claim_data = get_gdelt(claim_query)
                        for row in claim_data.get("articles", []):
                            url = row.get("url", "")
                            host = publisher_domain(url)
                            if host and row.get("title"):
                                claim_rows.append({
                                    "title": row.get("title", ""), "url": url,
                                    "publisher_domain": host, "source_name": host,
                                    "published": row.get("seendate", "")
                                })
                    except Exception as exc:
                        print("Claim-specific GDELT fallback unavailable:", path.name, type(exc).__name__, str(exc)[:120])
                saved_claim = 0
                for item in claim_rows:
                    overlap = len(set(claim_terms) & set(terms(item.get("title", "") + " " + item.get("summary", ""))))
                    if overlap >= 2 and save_candidate(item, path.name, overlap, seen, target_claim=claim):
                        saved += 1
                        saved_claim += 1
                    elif overlap >= 2:
                        save_candidate(item, path.name, overlap, seen, target_claim=claim)
                claim_searches.append({
                    "claim": claim, "query": claim_query,
                    "publisher_results": len(claim_rows),
                    "new_candidates": saved_claim
                })
                time.sleep(0.25)
            diagnostics.append({
                "draft": path.name, "query": query,
                "gdelt_results": gdelt_total, "gdelt_allowlisted": gdelt_allowed,
                "google_news_allowlisted": rss_total,
                "bing_news_direct_publisher_urls": bing_total,
                "saved_candidates": saved_for_draft + official_seeded,
                "official_sources_seeded": official_seeded,
                "rejected_low_overlap": rejected_overlap,
                "claim_specific_searches": claim_searches,
                "claim_specific_candidates": sum(x["new_candidates"] for x in claim_searches)
            })
            print("Topic source diagnostics:", json.dumps(diagnostics[-1], ensure_ascii=False))
        except Exception as exc:
            print("Topic discovery failed:", path.name, str(exc)[:160])
        time.sleep(0.35)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "drafts": diagnostics,
        "candidates_saved_this_run": saved,
        "note": "Discovery diagnostics only. Candidate count does not mean article text was fetched or claims were verified."
    }
    Path("research-reports").mkdir(exist_ok=True)
    Path("research-reports/topic-source-diagnostics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Topic-specific research discovery saved", saved, "allowlisted candidates.")

if __name__ == "__main__":
    main()
