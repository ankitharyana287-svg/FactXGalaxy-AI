#!/usr/bin/env python3
"""Find links to original studies, datasets and official records from source articles.

This is link discovery only. A linked paper or government page is not treated as
proof until its contents are fetched and each claim is checked against passages.
"""
import json, re, time, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone

from research_priority import prioritize

DRAFTS = Path("research-drafts")
INBOX = Path("research-inbox")
ALLOWED_ARTICLE = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "theguardian.com",
    "technologyreview.com", "nature.com", "science.org", "sciencemag.org",
    "arstechnica.com", "phys.org", "livescience.com", "space.com",
    "scientificamerican.com", "newscientist.com", "sciencedaily.com",
    "nasa.gov", "noaa.gov", "esa.int", "fda.gov", "usda.gov", "fsis.usda.gov", "vt.edu", "cfs.gov.hk", "epa.gov", "japan.travel", "jreast.co.jp", "jr-central.co.jp", "mhlw.go.jp", "mlit.go.jp", "oecd.org", "imo.org", "psu.edu", "loc.gov", "tdi.texas.gov", "whirlpool.com"
}
PRIMARY_DOMAINS = {
    "doi.org": "doi_record", "arxiv.org": "preprint",
    "pubmed.ncbi.nlm.nih.gov": "research_index", "pmc.ncbi.nlm.nih.gov": "full_text_research",
    "ncbi.nlm.nih.gov": "research_database", "nasa.gov": "official_agency",
    "noaa.gov": "official_agency", "esa.int": "official_agency",
    "nist.gov": "official_standard", "nsf.gov": "research_funder",
    "usgs.gov": "official_dataset", "data.gov": "government_dataset",
    "nature.com": "journal_or_research", "science.org": "journal_or_research",
    "sciencemag.org": "journal_or_research", "cell.com": "journal_or_research",
    "pnas.org": "journal_or_research", "royalsocietypublishing.org": "journal_or_research",
    "ieee.org": "technical_research", "acm.org": "technical_research",
    "who.int": "official_agency", "cdc.gov": "official_agency",
    "japan.travel": "official_tourism_guidance", "jreast.co.jp": "official_rail_operator", "jr-central.co.jp": "official_rail_operator",
    "mhlw.go.jp": "official_labour_statistics", "mlit.go.jp": "official_transport_policy",
    "oecd.org": "international_statistics", "imo.org": "intergovernmental_maritime_authority"
}

def host_ok(host, domains):
    host = (host or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in domains)

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            a = dict(attrs)
            href = a.get("href", "")
            if href:
                self.items.append((href, a.get("title", "")))

def main():
    found = 0
    recent_drafts = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:1]
    # Always include drafts explicitly queued for a focused evidence audit.
    priority = []
    for candidate in DRAFTS.glob("*.json"):
        try:
            if json.loads(candidate.read_text(encoding="utf-8")).get("force_research_review"):
                priority.append(candidate)
        except Exception:
            pass
    priority = prioritize(priority)
    recent_drafts = list(dict.fromkeys(priority + recent_drafts))[:1]
    for path in recent_drafts:
        try:
            draft = json.loads(path.read_text(encoding="utf-8"))
            topic_context = " ".join([
                str(draft.get("title", "")),
                " ".join(str(x) for x in (draft.get("key_points") or [])),
                " ".join(str(x) for x in (draft.get("claims_to_check") or []))
            ]).lower()
            name_letter_urls = {
                "https://pubmed.ncbi.nlm.nih.gov/18110193/",
                "https://pubmed.ncbi.nlm.nih.gov/21315874/",
                "https://pubmed.ncbi.nlm.nih.gov/16000270/"
            }
            existing_urls = {
                str(item.get("url", "")).rstrip("/")
                for item in (draft.get("primary_source_candidates") or [])
                if isinstance(item, dict)
            }
            is_name_letter_topic = any(term in topic_context for term in (
                "name initial", "name-letter", "name letter", "barnum effect", "alphabet-based personality"
            ))
            if (draft.get("primary_source_scan_at") and draft.get("primary_source_candidates")
                    and not any(term in topic_context for term in ("microwave", "magnetron", "microwave heating", "microwave oven"))
                    and (not is_name_letter_topic or all(url.rstrip("/") in existing_urls for url in name_letter_urls))):
                continue
            candidates, seen = [], set()
            # Topic-specific research for name-letter effects and Barnum-style readings.
            # These are candidates only; each claim still needs an exact passage match.
            if is_name_letter_topic:
                candidates.extend([
                    {
                        "url": "https://pubmed.ncbi.nlm.nih.gov/18110193/",
                        "domain": "pubmed.ncbi.nlm.nih.gov",
                        "source_type": "primary_peer_reviewed_study",
                        "link_text": "Forer (1949) — The Fallacy of Personal Validation",
                        "discovered_from": "curated name-letter/Barnum primary-study seed"
                    },
                    {
                        "url": "https://pubmed.ncbi.nlm.nih.gov/21315874/",
                        "domain": "pubmed.ncbi.nlm.nih.gov",
                        "source_type": "primary_peer_reviewed_study",
                        "link_text": "Mason & Budge (2011) — Schizotypy, Self-Referential Thinking and the Barnum Effect",
                        "discovered_from": "curated name-letter/Barnum primary-study seed"
                    },
                    {
                        "url": "https://pubmed.ncbi.nlm.nih.gov/16000270/",
                        "domain": "pubmed.ncbi.nlm.nih.gov",
                        "source_type": "primary_peer_reviewed_study",
                        "link_text": "Hodson & Olson (2005) — Testing the Generality of the Name Letter Effect",
                        "discovered_from": "curated name-letter/Barnum primary-study seed"
                    }
                ])
            # Official microwave-science sources. Candidates are fetched and
            # claim-matched by crosscheck_research.py before they count as evidence.
            is_microwave_topic = any(term in topic_context for term in (
                "microwave", "magnetron", "microwave heating", "microwave oven"
            ))
            if is_microwave_topic:
                candidates.extend([
                    {
                        "url": "https://www.fda.gov/radiation-emitting-products/resources-you-radiation-emitting-products/microwave-ovens",
                        "domain": "www.fda.gov",
                        "source_type": "official_primary_source",
                        "link_text": "U.S. FDA — Microwave Ovens: Cooking with Microwaves",
                        "discovered_from": "topic-specific official source seed"
                    },
                    {
                        "url": "https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/cooking-microwave-ovens",
                        "domain": "www.fsis.usda.gov",
                        "source_type": "official_primary_source",
                        "link_text": "USDA FSIS — Cooking with Microwave Ovens",
                        "discovered_from": "topic-specific official source seed"
                    },
                    {
                        "url": "https://www.cfs.gov.hk/english/programme/programme_rafs/programme_rafs_ft_02_01.html",
                        "domain": "www.cfs.gov.hk",
                        "source_type": "official_food_safety_authority",
                        "link_text": "Hong Kong Centre for Food Safety — Microwave Cooking Principles",
                        "discovered_from": "topic-specific official source seed"
                    },
                    {
                        "url": "https://www.epa.gov/radtown/non-ionizing-radiation-used-microwave-ovens",
                        "domain": "www.epa.gov",
                        "source_type": "official_agency",
                        "link_text": "U.S. EPA — Non-Ionizing Radiation Used in Microwave Ovens",
                        "discovered_from": "topic-specific official source seed"
                    },
                    {
                        "url": "https://www.pubs.ext.vt.edu/content/pubs_ext_vt_edu/en/FST/FST-324/FST-324.html",
                        "domain": "www.pubs.ext.vt.edu",
                        "source_type": "official_university_extension",
                        "link_text": "Virginia Tech — How Microwave Technology Processes Foods",
                        "discovered_from": "topic-specific university source seed"
                    },
                    {
                        "url": "https://www.ccohs.ca/oshanswers/phys_agents/microwave_ovens.html",
                        "domain": "www.ccohs.ca",
                        "source_type": "official_occupational_health_authority",
                        "link_text": "Canadian Centre for Occupational Health and Safety — Microwave Ovens and their Hazards",
                        "discovered_from": "topic-specific independent public health source seed"
                    },

                    {
                        "url": "https://www.tdi.texas.gov/pubs/videoresource/t5microwaveoven.pdf",
                        "domain": "tdi.texas.gov",
                        "source_type": "official_state_government_safety_source",
                        "link_text": "Texas Department of Insurance — Microwave Oven Safety",
                        "discovered_from": "topic-specific official source seed"
                    },
                    {
                        "url": "https://producthelp.whirlpool.com/Cooking/Microwaves/Countertop_Microwave/Cooking_Performance/Microwave_Cooking_Tips_-_Countertop_Microwave",
                        "domain": "whirlpool.com",
                        "source_type": "manufacturer_technical_guidance",
                        "link_text": "Whirlpool — Microwave Cooking Tips",
                        "discovered_from": "topic-specific technical source seed"
                    },
                    {
                        "url": "https://www.psu.edu/news/research/story/probing-question-how-do-microwaves-cook-food",
                        "domain": "www.psu.edu",
                        "source_type": "university_research_explainer",
                        "link_text": "Penn State — How Do Microwaves Cook Food?",
                        "discovered_from": "topic-specific university source seed"
                    },
                    {
                        "url": "https://webarchive-beta.loc.gov/playback-services/general/20230827193110mp_/https%3A/www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/cooking-microwave-ovens",
                        "domain": "webarchive-beta.loc.gov",
                        "source_type": "official_usda_guidance_archived",
                        "link_text": "USDA FSIS — Cooking with Microwave Ovens (Library of Congress web archive)",
                        "discovered_from": "topic-specific archived official source seed"
                    }
                ])
            # Curated peer-reviewed studies for psychology drafts. These are
            # discovery candidates only; the cross-check must fetch each paper
            # and match claim-specific passages before any evidence can count.
            if any(term in topic_context for term in ("psychology", "mirroring", "social pain", "decision making", "nonconscious mimicry")):
                candidates.extend([
                    {
                        "url": "https://pubmed.ncbi.nlm.nih.gov/10402679/",
                        "domain": "pubmed.ncbi.nlm.nih.gov",
                        "source_type": "primary_peer_reviewed_study",
                        "link_text": "Chartrand & Bargh (1999) — The Chameleon Effect",
                        "discovered_from": "curated psychology primary-study seed"
                    },
                    {
                        "url": "https://pubmed.ncbi.nlm.nih.gov/14551436/",
                        "domain": "pubmed.ncbi.nlm.nih.gov",
                        "source_type": "primary_peer_reviewed_study",
                        "link_text": "Eisenberger et al. (2003) — Does Rejection Hurt?",
                        "discovered_from": "curated psychology primary-study seed"
                    },
                    {
                        "url": "https://www.nature.com/articles/nn.2112",
                        "domain": "www.nature.com",
                        "source_type": "primary_peer_reviewed_study",
                        "link_text": "Soon et al. (2008) — Unconscious Determinants of Free Decisions",
                        "discovered_from": "curated psychology primary-study seed"
                    }
                ])
            # Add official, directly relevant records for Japan topics. These are
            # candidates only; crosscheck_research.py must fetch and inspect them.
            if any(term in topic_context for term in ("japan", "japanese", "driverless", "autonomous transport")):
                candidates.extend([
                    {
                        "url": "https://www.japan.travel/en/faq/",
                        "domain": "www.japan.travel",
                        "source_type": "official_tourism_guidance",
                        "link_text": "Japan National Tourism Organization — Rules and Manners FAQ",
                        "discovered_from": "topic-specific official source seed"
                    },
                    {
                        "url": "https://global.jr-central.co.jp/en/goldenroute/shinkansen/",
                        "domain": "global.jr-central.co.jp",
                        "source_type": "official_rail_operator",
                        "link_text": "JR Central — Shinkansen mobile phone guidance",
                        "discovered_from": "topic-specific official source seed"
                    }
                ])
            source_urls = list((draft.get("sources") or [])[:3])
            for lead_path in INBOX.glob("*.json"):
                try:
                    lead = json.loads(lead_path.read_text(encoding="utf-8"))
                    if lead.get("related_draft") == path.name and lead.get("source_url"):
                        source_urls.append(lead["source_url"])
                except Exception:
                    pass
            for source_url in list(dict.fromkeys(source_urls))[:5]:
                p = urlparse(str(source_url))
                google_news_wrapper = (p.hostname or "").lower() == "news.google.com" and p.path.startswith("/rss/articles/")
                if p.scheme != "https" or not (host_ok(p.hostname, ALLOWED_ARTICLE) or google_news_wrapper):
                    continue
                headers = {
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/122 Safari/537.36 FactXGalaxyPrimarySourceScout/2.0",
                    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "identity",
                    "Connection": "close"
                }
                try:
                    last_error = None
                    for attempt in range(2):
                        try:
                            req = urllib.request.Request(source_url, headers=headers)
                            with urllib.request.urlopen(req, timeout=12) as response:
                                final_url = response.geturl()
                                if not host_ok(urlparse(final_url).hostname, ALLOWED_ARTICLE):
                                    raise ValueError("Redirect left the approved publisher allowlist: " + final_url[:180])
                                raw = response.read(2_000_000).decode("utf-8", "replace")
                            last_error = None
                            break
                        except Exception as fetch_error:
                            last_error = fetch_error
                            if attempt < 1:
                                time.sleep(1)
                    if last_error:
                        raise last_error
                    parser = Links()
                    parser.feed(raw)
                    for href, label in parser.items:
                        target = urljoin(final_url, href).split("#")[0]
                        tp = urlparse(target)
                        if tp.scheme != "https" or not tp.hostname:
                            continue
                        kind = next((v for d, v in PRIMARY_DOMAINS.items() if host_ok(tp.hostname, {d})), None)
                        if not kind or target in seen or target == final_url:
                            continue
                        # Avoid generic homepage/navigation links; prefer persistent records.
                        if kind == "doi_record" and not re.search(r"/10\.\d{4,9}/", tp.path):
                            continue
                        seen.add(target)
                        candidates.append({
                            "url": target, "domain": tp.hostname.lower(),
                            "source_type": kind, "link_text": re.sub(r"\s+", " ", label)[:180],
                            "discovered_from": final_url
                        })
                except Exception as exc:
                    print("Primary-source page unavailable:", path.name, type(exc).__name__, str(exc)[:180])
            draft["primary_source_candidates"] = candidates[:12]
            draft["primary_source_scan_at"] = datetime.now(timezone.utc).isoformat()
            draft["primary_source_scan_note"] = (
                "Links are candidate original evidence only. They are not verified until the page is fetched, "
                "its methodology/context is read, and exact claim support is checked."
            )
            path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            found += len(candidates[:12])
        except Exception as exc:
            print("Primary-source scan failed:", path.name, str(exc)[:180])
    print("Primary-source link scan complete; candidate links discovered:", found)

if __name__ == "__main__":
    main()
