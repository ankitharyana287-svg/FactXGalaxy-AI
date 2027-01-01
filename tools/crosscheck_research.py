#!/usr/bin/env python3
"""Attach an independent-source evidence review to research drafts.

This is an AI-assisted cross-check, not a factual certification. Drafts stay
UNVERIFIED and outside the production queue until a human checks every source.
"""
import hashlib
import io
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_team import call_openai, call_gemini
from research_priority import select_review_candidates

INBOX = Path("research-inbox")
DRAFTS = Path("research-drafts")
ALLOWED = {"nasa.gov", "noaa.gov", "esa.int", "technologyreview.com", "nature.com", "sciencedaily.com", "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "theguardian.com", "science.org", "sciencemag.org", "arstechnica.com", "phys.org", "livescience.com", "space.com", "scientificamerican.com", "newscientist.com", "doi.org", "arxiv.org", "ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov", "nist.gov", "nsf.gov", "usgs.gov", "data.gov", "cell.com", "pnas.org", "royalsocietypublishing.org", "ieee.org", "acm.org", "who.int", "cdc.gov", "fda.gov", "usda.gov", "fsis.usda.gov", "vt.edu", "cfs.gov.hk", "epa.gov", "japan.travel", "jreast.co.jp", "jr-central.co.jp", "mhlw.go.jp", "mlit.go.jp", "oecd.org", "imo.org", "psu.edu", "loc.gov", "ccohs.ca", "tdi.texas.gov", "whirlpool.com"}
STOP = {"about", "after", "again", "also", "among", "because", "being", "could",
        "first", "from", "have", "into", "more", "most", "other", "over", "same",
        "some", "than", "that", "their", "there", "these", "this", "those", "through",
        "under", "using", "what", "when", "where", "which", "while", "with", "would",
        "your", "nasa", "noaa", "esa", "news", "science", "space", "the", "and", "for"}

class Extractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0
    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "nav", "footer", "header", "noscript", "svg"}:
            self.skip += 1
    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "nav", "footer", "header", "noscript", "svg"} and self.skip:
            self.skip -= 1
    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())

def domain(url):
    """Return an allow-listed publisher domain; Google News links are redirect wrappers only."""
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if host in {"news.google.com", "news.googleusercontent.com"}:
        return "google-news-wrapper"
    for registered in ALLOWED:
        if host == registered or host.endswith("." + registered):
            return registered
    raise ValueError("Unapproved source domain")

def fetch(url):
    """Fetch only allow-listed publisher pages; retry transient failures and report exact causes."""
    host = domain(url)
    if host == "google-news-wrapper" and not urlparse(url).path.startswith("/rss/articles/"):
        raise ValueError("Unapproved Google News URL path")
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/122 Safari/537.36 FactXGalaxyCrossCheck/2.0",
        "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "identity",
        "Connection": "close"
    }
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as response:
                final_url = response.geturl()
                final_host = domain(final_url)
                content_type = response.headers.get("Content-Type", "").lower()
                if final_host == "google-news-wrapper":
                    raise ValueError("Google News link stayed on redirect wrapper; use direct publisher URL")
                raw = response.read(2_000_000)
            break
        except Exception as exc:
            last = exc
            if attempt < 1:
                time.sleep(1)
    else:
        raise last
    if "application/pdf" in content_type or raw.startswith(b"%PDF"):
        try:
            from pypdf import PdfReader
            pdf = PdfReader(io.BytesIO(raw))
            body = " ".join(page.extract_text() or "" for page in pdf.pages)
        except Exception as exc:
            raise ValueError("PDF text extraction failed: {}".format(str(exc)[:160]))
    else:
        parser = Extractor()
        parser.feed(raw.decode("utf-8", errors="replace"))
        body = " ".join(parser.parts)
    body = re.sub(r"\s+", " ", body).strip()
    if len(body) < 500:
        raise ValueError("Insufficient source text after extraction ({} chars)".format(len(body)))
    return final_host, body[:150000]

def terms(value):
    words = re.findall(r"[a-z0-9]{3,}", value.lower())
    return {w for w in words if w not in STOP and not w.isdigit()}

def model(prompt):
    for name, fn in (("Gemini", call_gemini), ("OpenAI", call_openai)):
        try:
            answer = fn(prompt)
            if answer:
                return name, answer
        except Exception as exc:
            print(name, "unavailable:", str(exc)[:200])
    return None, None

def topic_terms(value):
    return {w for w in re.findall(r"[a-z0-9]{3,}", str(value).lower())
            if w not in STOP and not w.isdigit()}

def named_anchors(value):
    # Exclude generic headline, format and broad subject words. Otherwise a source
    # about baboons can match a lizard/food-safety topic merely because both
    # mention generic words such as food, science or shorts.
    generic = STOP | {
        "real", "magic", "sirf", "hype", "secret", "crazy", "amazing",
        "what", "how", "why", "when", "from", "last", "happens", "happen",
        "falls", "fall", "into", "your", "shorts", "short", "science",
        "documentary", "food", "video", "videos", "guide", "explained",
        "facts", "fact", "truth", "myth", "does", "did", "can", "could",
        "will", "would", "should", "the", "and", "for", "with", "about",
        "if", "is", "are", "was", "were"
    }
    return {w.casefold() for w in re.findall(r"\b(?:[A-Z][a-z]{2,}|[A-Z]{2,})\b", str(value))
            if w.casefold() not in generic and len(w) >= 3}

def source_matches_topic(title, body, topic, anchors):
    """Require multiple topic-specific terms; one broad word like 'invisible' is not enough."""
    title_words = topic_terms(title)
    topic_words = topic_terms(topic)
    body_words = topic_terms(body[:150000])
    broad = {
        "air", "invisible", "gas", "gases", "science", "scientific", "facts",
        "fact", "amazing", "explained", "video", "short", "shorts", "world",
        "new", "study", "research", "technology", "latest", "what", "how"
    }
    distinctive = topic_words - broad
    title_overlap = len(distinctive & title_words)
    body_overlap = len(distinctive & body_words)
    # Domain-specific guard: microwave drafts must cite pages actually about
    # microwave ovens/food heating, not unrelated pages that merely mention water.
    if "microwave" in topic_words or "magnetron" in topic_words:
        microwave_context = title_words | body_words
        subject_present = bool({"microwave", "microwaves"} & microwave_context)
        supporting_terms = {
            "magnetron", "oven", "ovens", "food", "molecules", "vibrate",
            "vibration", "heating", "heated", "heat", "conduction", "penetrate"
        }
        subject_detail = len(supporting_terms & body_words)
        food_context = bool({
            "food", "foods", "cooking", "cook", "cooked", "heating", "heated"
        } & body_words)
        return subject_present and food_context and subject_detail >= 2
    # A named anchor is only a hint. It must be accompanied by multiple
    # topic-specific terms so an unrelated water article cannot match.
    anchor_match = bool(anchors & (title_words | body_words))
    return (title_overlap >= 2 or body_overlap >= 3 or
            (anchor_match and body_overlap >= 1 and bool(distinctive & body_words)))

def retrieve_passages(claim, source_text, limit=4, anchors=None, topic_words=None):
    """Return exact claim-specific passages; use adjacent sentences only for split mechanisms."""
    words = topic_terms(claim)
    topic_words = topic_words or set()
    claim_text = str(claim or "").casefold()
    allow_windows = ("water molecules" in claim_text or
                     ("penetrate" in claim_text and "conduction" in claim_text) or
                     ("shape" in claim_text and "size" in claim_text and
                      ("fat" in claim_text or "sugar" in claim_text)))
    sentences = [re.sub(r"\s+", " ", part).strip()
                 for part in re.split(r"(?<=[.!?])\s+", source_text)]
    sentences = [part for part in sentences if part]
    ranked = []
    seen = set()
    widths = (1, 2, 3) if allow_windows else (1,)
    for width in widths:
        for start_index in range(len(sentences) - width + 1):
            candidate = " ".join(sentences[start_index:start_index + width]).strip()[:1200]
            folded = candidate.casefold()
            if not candidate or folded in seen:
                continue
            if not claim_quote_is_semantically_specific(claim, candidate):
                continue
            seen.add(folded)
            candidate_words = topic_terms(candidate)
            score = len(words & candidate_words) + len(topic_words & candidate_words)
            ranked.append((score - (width - 1) * 0.25, -width, candidate))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [passage for _, _, passage in ranked[:limit]]

def claim_quote_is_semantically_specific(claim, quote):
    """Require claim-specific language; water-molecule claims need explicit water evidence."""    claim_text = " ".join(str(claim or "").split()).casefold()
    quote_text = " ".join(str(quote or "").split()).casefold()
    if "water molecules" in claim_text:
        return ("water" in quote_text and "molecul" in quote_text
                and any(term in quote_text for term in ("vibrat", "rotat", "excit", "flip", "align", "revers"))
                and any(term in quote_text for term in ("heat", "temperature", "thermal")))
    if "higher water content" in claim_text or ("water content" in claim_text and "faster" in claim_text):
        return (any(term in quote_text for term in ("water content", "moisture content", "high-moisture"))
                and any(term in quote_text for term in ("faster", "quick", "rapid", "heating rate", "cook faster")))
    if "shape" in claim_text and "size" in claim_text and "fat" in claim_text and "sugar" in claim_text:
        return (all(term in quote_text for term in ("shape", "size", "fat", "sugar"))
                and any(term in quote_text for term in ("affect", "influence", "depend", "determin")))
    if "magnetron" in claim_text:
        return ("magnetron" in quote_text and "microwave" in quote_text
                and any(term in quote_text for term in ("produce", "generat", "convert")))
    if "shape" in claim_text and "size" in claim_text and "fat" in claim_text and "sugar" in claim_text:
        return (all(term in quote_text for term in ("shape", "size", "fat", "sugar"))
                and any(term in quote_text for term in ("affect", "influence", "depend")))
    if "penetrate" in claim_text and "conduction" in claim_text:
        return ("penetrat" in quote_text and
                any(term in quote_text for term in ("conduct", "heat reach", "heat transfer")))
    # Handle a negatively phrased myth-check claim. The exact source must
    # explicitly negate cooking "from the inside out"; mere topic overlap
    # or a positive statement must never count as support.
    if "inside out" in claim_text and "cook" in claim_text:
        has_negation = (any(phrase in quote_text for phrase in (
            "does not cook", "do not cook", "doesn't cook",
            "does not cook food", "not cook food"
        )) or bool(re.search(r"\bno\b", quote_text)))
        return has_negation and "inside out" in quote_text
    stop = STOP | {"does", "do", "did", "make", "like", "such", "inside", "from",
                   "food", "foods", "microwave", "microwaves", "oven", "ovens"}
    words = [w for w in re.findall(r"[a-z0-9]{3,}", claim_text)
             if w not in stop and not w.isdigit()]
    quote_words = re.findall(r"[a-z0-9]{3,}", quote_text)
    matched = {w for w in words if any(
        q.startswith(w[:5]) or w.startswith(q[:5]) for q in quote_words
        if len(w) >= 4 and len(q) >= 4
    )}
    return len(matched) >= 2


def repair_claim_quotes_from_passages(review, passage_candidates):
    """Keep a claim supported only when its exact quote is in its cited URL's fetched passages."""
    by_claim = {str(row.get("claim", "")).strip(): row.get("sources", [])
                for row in passage_candidates if isinstance(row, dict)}
    for item in review.get("claim_checks", []):
        if not isinstance(item, dict):
            continue
        claim = str(item.get("claim", "")).strip()
        quote = " ".join(str(item.get("exact_quote", "")).split())
        urls = set(item.get("supporting_source_urls") or [])
        quote_folded = quote.casefold()
        already_grounded = bool(quote and claim_quote_is_semantically_specific(claim, quote)
            and any(str(source.get("url", "")) in urls
                and any(quote_folded in " ".join(str(p).split()).casefold()
                        for p in source.get("exact_passages", []) if p)
                for source in by_claim.get(claim, []) if isinstance(source, dict)))
        if already_grounded:
            continue

        replacement = None
        for source in by_claim.get(claim, []):
            if not isinstance(source, dict):
                continue
            for passage in source.get("exact_passages", []):
                candidate = " ".join(str(passage).split())
                if candidate and claim_quote_is_semantically_specific(claim, candidate):
                    replacement = (candidate, str(source.get("url", "")))
                    break
            if replacement:
                break

        if replacement and replacement[1]:
            item["exact_quote"] = replacement[0]
            item["supporting_source_urls"] = [replacement[1]]
            item["status"] = "supported"
            item["explanation"] = (
                "Quote was replaced with a verbatim, claim-specific passage from the exact fetched URL."
            )
        else:
            item["exact_quote"] = ""
            item["supporting_source_urls"] = []
            item["status"] = "not_mentioned"
            item["explanation"] = (
                "No retrieved passage both matched this claim specifically and verified against a cited URL."
            )

    if any(isinstance(item, dict) and item.get("status") != "supported"
           for item in review.get("claim_checks", [])):
        if review.get("overall_status") == "CORROBORATED":
            review["overall_status"] = "MIXED"
    return review

def claim_has_two_independent_domains(claim, passages):
    """Require claim-specific retrieved passages from two distinct allow-listed domains."""
    found = set()
    for source in passages if isinstance(passages, list) else []:
        if not isinstance(source, dict) or not source.get("exact_passages"):
            continue
        try:
            host = domain(str(source.get("url", "")))
        except Exception:
            continue
        if host != "google-news-wrapper" and any(
            claim_quote_is_semantically_specific(claim, passage)
            for passage in source.get("exact_passages", [])
        ):
            found.add(host)
    return len(found) >= 2


def annotate_claim_corroboration(review, passage_candidates):
    """A review is CORROBORATED only when every claim has passages from 2 domains."""
    rows = {str(row.get("claim", "")).strip(): row.get("sources", [])
            for row in passage_candidates if isinstance(row, dict)}
    checks = review.get("claim_checks", [])
    expected = {claim for claim in rows if claim}
    indexed = {str(item.get("claim", "")).strip(): item
               for item in checks if isinstance(item, dict)}
    all_two_source = bool(expected) and set(indexed) == expected
    for claim in expected:
        sources = rows.get(claim, [])
        domains = set()
        for source in sources:
            if not isinstance(source, dict) or not source.get("exact_passages"):
                continue
            try:
                host = domain(str(source.get("url", "")))
            except Exception:
                continue
            if host != "google-news-wrapper" and any(
                claim_quote_is_semantically_specific(claim, passage)
                for passage in source.get("exact_passages", [])
            ):
                domains.add(host)
        check = indexed.get(claim)
        if check is not None:
            check["corroboration_domains"] = sorted(domains)
            check["corroborated_by_two_domains"] = len(domains) >= 2
        if len(domains) < 2 or not check or check.get("status") != "supported":
            all_two_source = False
    review["all_claims_corroborated_by_two_domains"] = all_two_source
    if not all_two_source and review.get("overall_status") == "CORROBORATED":
        review["overall_status"] = "INSUFFICIENT"
    return review

def prior_review_is_grounded(expected_claims, checks, passages_by_claim):
    """Only skip a prior review when every exact quote is semantic- and URL-grounded."""
    expected = {str(x).strip() for x in expected_claims if str(x).strip()}
    indexed = {str(x.get("claim", "")).strip(): x for x in checks if isinstance(x, dict)}
    if not expected or set(indexed) != expected:
        return False
    for claim in expected:
        item = indexed[claim]
        quote = " ".join(str(item.get("exact_quote", "")).split()).casefold()
        urls = set(item.get("supporting_source_urls") or [])
        if item.get("status") != "supported" or not quote or not urls:
            return False
        if not claim_has_two_independent_domains(claim, passages_by_claim.get(claim, [])):
            return False
        if not claim_quote_is_semantically_specific(claim, quote):
            return False
        if not any(
            str(source.get("url", "")) in urls
            and any(quote in " ".join(str(p).split()).casefold()
                    for p in source.get("exact_passages", []) if p)
            for source in passages_by_claim.get(claim, [])
            if isinstance(source, dict)
        ):
            return False
    return True

def main():
    checked = 0
    recent_drafts = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:1]
    # Always include drafts explicitly queued for a focused evidence audit.
    priority = []
    for candidate in DRAFTS.glob("*.json"):
        try:
            if json.loads(candidate.read_text(encoding="utf-8")).get("force_research_review"):
                priority.append(candidate)
        except Exception:
            pass
    priority = select_review_candidates(priority, limit=1)
    recent_drafts = list(dict.fromkeys(priority + recent_drafts))[:1]
    for path in recent_drafts:
        try:
            draft = json.loads(path.read_text(encoding="utf-8"))
            prior = draft.get("cross_source_review") or {}
            expected_prior = {str(x).strip() for x in (draft.get("claims_to_check") or draft.get("key_points") or []) if str(x).strip()}
            prior_checks = {str(x.get("claim", "")).strip(): x for x in prior.get("claim_checks", []) if isinstance(x, dict)}
            prior_passages = {
                str(row.get("claim", "")).strip(): [
                    source for source in row.get("sources", []) if isinstance(source, dict)
                ]
                for row in prior.get("retrieved_passages_by_claim", []) if isinstance(row, dict)
            }
            prior_grounded = prior_review_is_grounded(expected_prior, list(prior_checks.values()), prior_passages)
            if prior.get("status") == "CORROBORATED" and prior_grounded:                print("Skipping fully grounded prior review:", path.name)
                continue
            primary = (draft.get("title", "") + " " + draft.get("source_title", "") + " " +
                       draft.get("trend_reference_title", "") + " " + draft.get("hook", "") + " " +
                       " ".join(draft.get("key_points", []) if isinstance(draft.get("key_points"), list) else [])).strip()
            wanted = terms(primary)
            # Build relevance from the actual subject and claims, not promotional
            # trend headlines. The latter can contain unrelated channel/format words.
            topic_context = " ".join([
                str(draft.get("title", "")), str(draft.get("source_title", "")),
                " ".join(str(x) for x in (draft.get("key_points") or []) if x),
                " ".join(str(x) for x in (draft.get("claims_to_check") or []) if x)
            ])
            topic_words = topic_terms(topic_context)
            anchors = named_anchors(" ".join([
                str(draft.get("title", "")),
                " ".join(str(x) for x in (draft.get("key_points") or []) if x),
                " ".join(str(x) for x in (draft.get("claims_to_check") or []) if x)
            ]))
            if isinstance(draft.get("claims_to_check"), list):
                wanted |= terms(" ".join(str(x) for x in draft["claims_to_check"]))
            candidates = []
            draft_source_domains = set()
            for source_url in draft.get("sources", []):
                try:
                    draft_source_domains.add(domain(source_url))
                except Exception:
                    pass
            for lead_path in INBOX.glob("*.json"):
                try:
                    lead = json.loads(lead_path.read_text(encoding="utf-8"))
                    url = lead.get("source_url", "")
                    host = (lead.get("publisher_domain") or "").lower()
                    if not host:
                        host = domain(url)
                    else:
                        host = domain("https://" + host)
                    if url in draft.get("sources", []) or host in draft_source_domains:
                        continue
                    overlap = len(wanted & terms(lead.get("title", "") + " " + lead.get("feed_summary", "")))
                    directly_linked = lead.get("related_draft") == path.name
                    curated_primary = url in {
                        str(item.get("url", "")).strip()
                        for item in (draft.get("primary_source_candidates") or [])
                        if isinstance(item, dict)
                    }
                    if overlap >= 2 or directly_linked or curated_primary:
                        # Prefer the draft's explicitly curated official-source candidates over stale inbox leads.
                        priority = 200 if curated_primary else 100 if directly_linked else 0
                        candidates.append((overlap + priority, lead))
                except Exception:
                    continue
            candidates.sort(key=lambda item: item[0], reverse=True)
            claims_for_review = draft.get("claims_to_check") or draft.get("key_points", [])
            claims_for_review = claims_for_review if isinstance(claims_for_review, list) else []
            evidence = []
            seen_domains = set()
            for _, lead in candidates:
                if len(evidence) >= 2:
                    break
                try:
                    try:
                        host, body = fetch(lead["source_url"])
                        source_type = lead.get("source_type") or "independent_publisher_article"
                    except Exception as fetch_exc:
                        # RSS excerpts are discovery metadata, never corroborating evidence.
                        print("Skipping source without fetchable full publisher text:",
                              lead.get("publisher_domain", ""), type(fetch_exc).__name__, str(fetch_exc)[:180])
                        continue
                    if host in seen_domains:
                        continue
                    if not source_matches_topic(lead.get("title", ""), body, topic_context, anchors):
                        print("Rejecting unrelated source for topic:", lead.get("title", "")[:100])
                        continue
                    claim_passages = [
                        retrieve_passages(str(claim), body, anchors=anchors, topic_words=topic_words)
                        for claim in claims_for_review
                    ]
                    if not any(claim_passages):
                        print("Rejecting source without claim-specific passages:", lead.get("title", "")[:100])
                        continue
                    seen_domains.add(host)
                    evidence.append({
                        "source_name": lead.get("source_name", host),
                        "title": lead.get("title", ""),
                        "url": lead["source_url"],
                        "domain": host,
                        "source_type": source_type,
                        "text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                        "excerpt": body[:1600],
                        "text_for_review": body,
                    })
                except Exception as exc:
                    print("Could not fetch candidate source:", type(exc).__name__, str(exc)[:180])
            primary_evidence = []
            for candidate in draft.get("primary_source_candidates", [])[:8]:
                try:
                    url = candidate.get("url", "")
                    host, body = fetch(url)
                    candidate_title = candidate.get("title") or candidate.get("link_text") or ""
                    if not source_matches_topic(candidate_title, body, topic_context, anchors):
                        print("Rejecting unrelated primary source for topic:", candidate_title[:100])
                        continue
                    passages = []
                    for claim in claims_for_review:
                        passages.append({"claim": str(claim), "exact_passages": retrieve_passages(str(claim), body, anchors=anchors, topic_words=topic_words)})
                    if not any(row["exact_passages"] for row in passages):
                        print("Rejecting primary source without claim-specific passages:", candidate_title[:100])
                        continue
                    primary_evidence.append({
                        "source_name": candidate.get("link_text") or host,
                        "url": url, "domain": host,
                        "source_type": candidate.get("source_type", "primary_source_candidate"),
                        "text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                        "excerpt": body[:1600], "text_for_review": body, "claim_passages": passages
                    })
                except Exception as exc:
                    print("Could not fetch primary-source candidate:", type(exc).__name__, str(exc)[:180])
            if not evidence and not primary_evidence:
                draft["cross_source_review"] = {
                    "status": "NO_INDEPENDENT_MATCH_FOUND",
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "independent_sources": [],
                    "note": "No matching independent source was found in the current research inbox. This is not evidence that the claim is false."
                }
                path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                checked += 1
                continue
            # Record an actual fetch timestamp and source fingerprint for the
            # draft's first official source when it was successfully fetched.
            if primary_evidence:
                first_primary = primary_evidence[0]
                draft["source_fetched_at"] = datetime.now(timezone.utc).isoformat()
                draft["source_text_sha256"] = first_primary.get("text_sha256", "")
                draft["source_name"] = first_primary.get("source_name", draft.get("source_name", ""))
                draft["source_title"] = first_primary.get("title", draft.get("source_title", ""))
            passage_candidates = [
                {"claim": claim, "sources": [
                    {"url": item["url"], "domain": item["domain"],
                     "source_type": item.get("source_type", "independent_secondary_source"),
                     "exact_passages": retrieve_passages(str(claim), item.get("text_for_review", item["excerpt"]), anchors=anchors, topic_words=topic_words)}
                    for item in evidence + primary_evidence
                ]} for claim in claims_for_review
            ]
            prompt = (
                "Compare each claim ONLY with the exact retrieved passages below. Give priority to original studies, datasets and official records when relevant. Do not use outside knowledge. "
                "Return JSON only: overall_status (CORROBORATED, MIXED, CONFLICTING, INSUFFICIENT), "
                "claim_checks (claim, status supported/contradicted/not_mentioned, supporting_source_urls, "
                "exact_quote copied verbatim from a supplied passage or empty string, explanation), limitations. "
                "A claim is supported only if a passage explicitly states it. Never infer from topic similarity. "
                "The exact_quote must itself contain the key subject and mechanism in the claim; do not combine a generic quote about molecules with a claim specifically about water molecules. "
                "For claims containing 'water molecules', the selected quote must explicitly say water and molecules and describe vibration, rotation, or excitation producing heat.\n"
                "CLAIMS AND RETRIEVED PASSAGES:\n" + json.dumps(passage_candidates, ensure_ascii=False) +
                "\nTREND REFERENCE (inspiration only; not evidence):\n" + str((draft.get("trend_reference_urls") or [""])[0])
            )
            used, answer = model(prompt)
            if not answer:
                print("No configured AI provider; cross-source review skipped for", path.name)
                continue
            start, end = answer.find("{"), answer.rfind("}")
            review = json.loads(answer[start:end + 1])
            review = repair_claim_quotes_from_passages(review, passage_candidates)
            review = annotate_claim_corroboration(review, passage_candidates)
            if review.get("overall_status") not in {"CORROBORATED", "MIXED", "CONFLICTING", "INSUFFICIENT"}:
                raise ValueError("Invalid review status")
            draft["cross_source_review"] = {
                "status": review["overall_status"],
                "review_model": used,
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "independent_sources": [{k: v for k, v in item.items() if k != "text_for_review"} for item in evidence],
                "primary_sources_reviewed": [{k: v for k, v in item.items() if k != "text_for_review"} for item in primary_evidence],
                "claim_checks": review.get("claim_checks", []),
                "retrieved_passages_by_claim": passage_candidates,
                "limitations": review.get("limitations", []),
                "note": "AI-assisted evidence comparison only. Human must open sources and verify claims; draft remains UNVERIFIED."
            }
            draft["fact_status"] = "UNVERIFIED — independent-source review attached; human verification required"
            draft["queue_status"] = "draft_only"
            draft["publication_allowed"] = False
            path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            checked += 1
            print("Cross-source review attached:", path.name, review["overall_status"])
        except Exception as exc:
            print("Cross-source review failed for", path.name, ":", str(exc)[:300])
    print("Cross-source review processed", checked, "draft(s); none were approved for publication.")

if __name__ == "__main__":
    main()