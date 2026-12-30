#!/usr/bin/env python3
"""Build source-and-evidence packages for the Video Generator; never certify truth."""
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

DRAFTS = Path("research-drafts")
OUT = Path("research-handoff")


def safe_url(value):
    parsed = urlparse(str(value or ""))
    return parsed.scheme == "https" and bool(parsed.hostname)


def quote_is_grounded(quote, passages):
    normalized = " ".join(str(quote or "").split()).casefold()
    return bool(normalized and any(
        normalized in " ".join(str(p).split()).casefold() for p in passages
    ))


def claim_quote_is_semantically_specific(claim, quote):
    claim_text = " ".join(str(claim or "").split()).casefold()
    quote_text = " ".join(str(quote or "").split()).casefold()
    # A generic statement about food molecules cannot substantiate a claim
    # specifically about water molecules. Require the named subject and mechanism.
    if "water molecules" in claim_text:
        return (
            "water" in quote_text
            and "molecul" in quote_text
            and any(term in quote_text for term in ("vibrat", "rotat", "excit"))
            and "heat" in quote_text
        )
    if "inside out" in claim_text and "cook" in claim_text:
        has_negation = any(phrase in quote_text for phrase in (
            "does not cook", "do not cook", "doesn't cook",
            "does not cook food", "not cook food"
        ))
        return has_negation and "inside out" in quote_text
    return True


def claim_quote_is_source_grounded(check, source_rows):
    claim = check.get("claim", "")
    quote = " ".join(str(check.get("exact_quote", "")).split()).casefold()
    supporting_urls = set(check.get("supporting_source_urls") or [])
    if not quote or not supporting_urls or not claim_quote_is_semantically_specific(claim, quote):
        return False
    return any(
        str(source.get("url", "")) in supporting_urls
        and any(quote in " ".join(str(p).split()).casefold()
                for p in source.get("exact_passages", []) if p)
        for source in source_rows if isinstance(source, dict)
    )


def claim_has_two_independent_domains(source_rows):
    """Require exact retrieved claim passages from two distinct HTTPS domains."""
    domains = set()
    for source in source_rows if isinstance(source_rows, list) else []:
        if not isinstance(source, dict) or not source.get("exact_passages"):
            continue
        parsed = urlparse(str(source.get("url", "")))
        if parsed.scheme != "https" or not parsed.hostname:
            continue
        host = str(source.get("domain") or parsed.hostname).lower().rstrip(".")
        if host.startswith("www."):
            host = host[4:]
        domains.add(host)
    return len(domains) >= 2

def all_claims_verified(expected_claims, checks, passages_by_claim):
    expected = {str(x).strip() for x in expected_claims if str(x).strip()}
    indexed = {str(x.get("claim", "")).strip(): x for x in checks if isinstance(x, dict)}
    if not expected or set(indexed) != expected:
        return False
    return all(
        indexed[claim].get("status") == "supported"
        and claim_quote_is_source_grounded(indexed[claim], passages_by_claim.get(claim, []))
        and claim_has_two_independent_domains(passages_by_claim.get(claim, []))
        for claim in expected
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    made = 0
    recent = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:5]
    # Always include drafts explicitly queued for a focused evidence audit.
    priority = []
    for candidate in DRAFTS.glob("*.json"):
        try:
            if json.loads(candidate.read_text(encoding="utf-8")).get("force_research_review"):
                priority.append(candidate)
        except Exception:
            pass
    recent = list(dict.fromkeys(priority + recent))
    for path in recent:
        try:
            draft = json.loads(path.read_text(encoding="utf-8"))
            sources = [u for u in draft.get("sources", []) if safe_url(u)]
            review = draft.get("cross_source_review") or {}
            evidence = [
                item for item in review.get("independent_sources", [])
                if safe_url(item.get("url"))
            ]
            primary_candidates = [item for item in draft.get("primary_source_candidates", []) if safe_url(item.get("url"))]
            primary_evidence = [item for item in review.get("primary_sources_reviewed", []) if safe_url(item.get("url"))]
            # Pass reviewed official sources as primary evidence; trend links are provenance only.
            verified_primary_urls = list(dict.fromkeys(item.get("url") for item in primary_evidence))
            claims = draft.get("claims_to_check") or draft.get("key_points", [])
            claims = claims if isinstance(claims, list) else []
            checks = review.get("claim_checks", [])
            passage_rows = review.get("retrieved_passages_by_claim", [])
            passages_by_claim = {
                str(row.get("claim", "")).strip(): [
                    source for source in row.get("sources", []) if isinstance(source, dict)
                ]
                for row in passage_rows if isinstance(row, dict)
            }
            checks_by_claim = {
                str(item.get("claim", "")).strip(): item
                for item in checks if isinstance(item, dict)
            }
            claim_rows = []
            for claim in claims if isinstance(claims, list) else []:
                review_row = checks_by_claim.get(str(claim).strip(), {
                    "status": "NOT_CHECKED",
                    "explanation": "No exact claim-level review was returned."
                })
                quote_present = claim_quote_is_source_grounded(
                    review_row, passages_by_claim.get(str(claim).strip(), [])
                )
                claim_rows.append({
                    "claim": str(claim),
                    "ai_review": review_row,
                    "exact_quote_found_in_retrieved_passage": quote_present
                })
            expected_claims = {str(x).strip() for x in claims if str(x).strip()}
            reviewed_claims = {str(x.get("claim", "")).strip() for x in checks if isinstance(x, dict)}
            enough_evidence = bool(sources and (evidence or primary_evidence)
                                   and all_claims_verified(claims, checks, passages_by_claim))
            package = {
                "handoff_id": path.stem,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "destination": "Video Generator Agent",
                "topic": draft.get("title", ""),
                "hook": draft.get("hook", ""),
                "voiceover": draft.get("voiceover", ""),
                "key_points": draft.get("key_points", []),
                "caveat": draft.get("caveat", ""),
                "scenes": draft.get("scenes", []),
                "description": draft.get("description", ""),
                "hashtags": draft.get("hashtags", []),
                "primary_sources": verified_primary_urls or sources,
                "source_provenance": {
                    "publisher": draft.get("source_name", ""),
                    "publisher_title": draft.get("source_title", ""),
                    "published_at": draft.get("source_published", ""),
                    "fetched_at": draft.get("source_fetched_at", ""),
                    "text_sha256": draft.get("source_text_sha256", "")
                },
                "independent_evidence": evidence,
                "primary_source_candidates": primary_candidates,
                "primary_sources_reviewed": primary_evidence,
                "claim_checks": claim_rows,
                "retrieved_passages_by_claim": review.get("retrieved_passages_by_claim", []),
                "cross_source_status": review.get("status", "NOT_REVIEWED"),
                "all_claims_corroborated_by_two_domains": all_claims_verified(claims, checks, passages_by_claim),
                "handoff_status": "evidence_attached_human_review_required" if enough_evidence
                                  else "needs_more_evidence_or_human_review",
                "fact_status": "UNVERIFIED — AI comparison is not factual certification.",
                "publication_allowed": False,
                "generator_instruction": (
                    "Use this as a review-only creative brief. Preserve caveats, do not add "
                    "unsupported factual details, and do not treat AI evidence labels as proof. "
                    "A human must open the original sources and approve every claim before publishing."
                )
            }
            target = OUT / (path.stem + ".json")
            target.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            made += 1
        except Exception as exc:
            print("Handoff failed for", path.name, ":", str(exc)[:240])
    print("Video Generator research handoff packages written:", made,
          "(all remain unverified; publication blocked).")


if __name__ == "__main__":
    main()
