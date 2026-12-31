#!/usr/bin/env python3
"""Score research-draft completeness and flag stale/duplicate items; never certify truth."""
import hashlib, json, re
from difflib import SequenceMatcher
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from crosscheck_research import claim_quote_is_semantically_specific, domain as approved_domain
from research_priority import prioritize

DRAFTS = Path("research-drafts")
REPORTS = Path("research-reports")
REQUIRED = ("title", "hook", "voiceover", "key_points", "caveat", "scenes", "description", "hashtags", "claims_to_check")


def fact_status_for_checks(checks):
    """Separate a completed evidence gate from the still-required human release review."""
    if checks.get("evidence_gate_pass"):
        return "RESEARCH EVIDENCE PASS — human review required before publication"
    return "UNVERIFIED — evidence requirements not met"


def water_molecule_quote_supports_claim(claim, quote):
    """Accept exact thermal wording such as temperature rise as well as the word heat."""
    if "water molecules" not in str(claim).casefold():
        return True
    quote = str(quote).casefold()
    return (
        "water" in quote and "molecul" in quote
        and any(term in quote for term in ("vibrat", "rotat", "excit"))
        and any(term in quote for term in ("heat", "temperature", "thermal"))
    )

def main():
    REPORTS.mkdir(exist_ok=True)
    rows, seen = [], {}
    recent = sorted(DRAFTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:5]
    # Always include drafts explicitly queued for a focused evidence audit.
    priority = []
    for candidate in DRAFTS.glob("*.json"):
        try:
            if json.loads(candidate.read_text(encoding="utf-8")).get("force_research_review"):
                priority.append(candidate)
        except Exception:
            pass
    priority = prioritize(priority)
    recent = list(dict.fromkeys(priority + recent))
    for path in recent:
        try:
            draft = json.loads(path.read_text(encoding="utf-8"))
            missing = [key for key in REQUIRED if not draft.get(key)]
            raw_claims = draft.get("claims_to_check") or draft.get("key_points", [])
            claims = raw_claims if isinstance(raw_claims, list) else []
            urls = draft.get("sources", []) if isinstance(draft.get("sources"), list) else []
            valid_urls = [u for u in urls if urlparse(u).scheme == "https" and urlparse(u).hostname]
            title_key = re.sub(r"[^a-z0-9]+", "", str(draft.get("title", "")).lower())
            duplicate_match = max((SequenceMatcher(None, title_key, old).ratio() for old in seen), default=0)
            duplicate = bool(title_key and (title_key in seen or duplicate_match >= 0.82))
            if title_key and not duplicate: seen[title_key] = path.name
            try:
                fetched = datetime.fromisoformat(str(draft.get("source_published") or draft.get("source_fetched_at", "")).replace("Z", "+00:00"))
                age_days = max(0, (datetime.now(timezone.utc) - fetched).total_seconds() / 86400)
            except Exception:
                age_days = None
            review = draft.get("cross_source_review") or {}
            claim_checks = review.get("claim_checks", []) if isinstance(review.get("claim_checks"), list) else []
            checked_claims = {str(x.get("claim", "")).strip() for x in claim_checks if isinstance(x, dict)}
            expected_claims = {str(x).strip() for x in claims if str(x).strip()}
            passage_rows = review.get("retrieved_passages_by_claim", [])
            passage_claims = {str(x.get("claim", "")).strip() for x in passage_rows if isinstance(x, dict) and any(s.get("exact_passages") for s in x.get("sources", []) if isinstance(s, dict))}
            passages_by_claim = {
                str(row.get("claim", "")).strip(): [
                    source for source in row.get("sources", []) if isinstance(source, dict)
                ]
                for row in passage_rows if isinstance(row, dict)
            }
            def quote_matches_cited_source(item):
                claim = " ".join(str(item.get("claim", "")).split()).casefold()
                quote = " ".join(str(item.get("exact_quote", "")).split()).casefold()
                supporting_urls = set(item.get("supporting_source_urls") or [])
                # Reject generic "molecules vibrate" wording when the claim
                # specifically says water molecules; the quote itself must name water.
                water_claim_supported = water_molecule_quote_supports_claim(claim, quote)
                inside_out_claim_supported = (
                    "inside out" not in claim or "cook" not in claim
                    or (
                        any(phrase in quote for phrase in (
                            "does not cook", "do not cook", "doesn't cook",
                            "does not cook food", "not cook food"
                        ))
                        and "inside out" in quote
                    )
                )
                return bool(quote and supporting_urls and water_claim_supported
                            and inside_out_claim_supported) and any(
                    str(source.get("url", "")) in supporting_urls
                    and any(quote in " ".join(str(p).split()).casefold()
                            for p in source.get("exact_passages", []) if p)
                    for source in passages_by_claim.get(str(item.get("claim", "")).strip(), [])
                )
            supported_with_grounded_quotes = {
                str(item.get("claim", "")).strip() for item in claim_checks
                if isinstance(item, dict) and item.get("status") == "supported"
                and quote_matches_cited_source(item)
            }
            primary_candidates = draft.get("primary_source_candidates", [])
            primary_reviewed = review.get("primary_sources_reviewed", [])
            independent_sources = review.get("independent_sources", []) if isinstance(review.get("independent_sources"), list) else []
            independent_domains = {
                str(item.get("domain") or urlparse(str(item.get("url", ""))).hostname or "").lower()
                for item in independent_sources + primary_reviewed if isinstance(item, dict)
            }
            evidence_urls = [
                item.get("url") for item in independent_sources + primary_reviewed
                if isinstance(item, dict) and urlparse(str(item.get("url", ""))).scheme == "https"
            ]
            def every_claim_has_two_domains():
                if not expected_claims:
                    return False
                for claim in expected_claims:
                    domains = set()
                    for source in passages_by_claim.get(claim, []):
                        if not isinstance(source, dict) or not source.get("exact_passages"):
                            continue
                        try:
                            host = approved_domain(str(source.get("url", "")))
                        except Exception:
                            continue
                        if host != "google-news-wrapper" and any(
                            claim_quote_is_semantically_specific(claim, passage)
                            for passage in source.get("exact_passages", [])
                        ):
                            domains.add(host)
                    if len(domains) < 2:
                        return False
                return True
            checks = {
                "complete_schema": not missing,
                "every_claim_has_two_independent_domains": every_claim_has_two_domains(),
                "has_source_links": bool(valid_urls) and bool(evidence_urls),
                "has_claims_to_check": bool(draft.get("claims_to_check")),
                "has_independent_review": bool(independent_sources) or len({str(item.get("domain") or urlparse(str(item.get("url", ""))).hostname or "").lower().removeprefix("www.") for item in primary_reviewed if isinstance(item, dict)}) >= 2,
                "has_two_independent_sources": len(independent_domains) >= 2,
                "has_primary_source_candidate": bool(primary_candidates),
                "has_primary_source_reviewed": bool(primary_reviewed),
                "every_claim_reviewed": bool(expected_claims) and expected_claims == checked_claims,
                "every_claim_supported_by_ai_review": bool(expected_claims) and expected_claims == checked_claims and expected_claims.issubset(supported_with_grounded_quotes),
                "every_claim_has_retrieved_passage": bool(expected_claims) and expected_claims.issubset(passage_claims),
                "has_video_generator_handoff": (REPORTS.parent / "research-handoff" / (path.stem + ".json")).is_file(),
                "not_duplicate_title": not duplicate,
                "source_fetch_timestamp_present": age_days is not None,
                "source_not_stale_30d": age_days is not None and age_days <= 30,
            }
            checks["has_primary_research_source"] = any(
                isinstance(item, dict) and (
                    str(item.get("source_type", "")).startswith("official_")
                    or str(item.get("source_type", "")).startswith("primary_peer_reviewed_")
                )
                for item in primary_reviewed
            )
            checks["evidence_gate_pass"] = all([
                checks["has_two_independent_sources"],
                checks["every_claim_has_two_independent_domains"],
                checks["has_primary_source_reviewed"],
                checks["has_primary_research_source"],
                checks["every_claim_supported_by_ai_review"],
                checks["every_claim_has_retrieved_passage"],
                checks["has_video_generator_handoff"]
            ])
            score = round(100 * sum(checks.values()) / len(checks))
            row = {"file": str(path), "title": draft.get("title", ""), "quality_score": score,
                   "checks": checks, "missing_fields": missing, "source_age_days": round(age_days, 1) if age_days is not None else None,
                   "source_date_basis": "publisher publication date" if draft.get("source_published") else "fetch date fallback",
                   "cross_source_status": review.get("status", "NOT_REVIEWED"),
                   "claims_expected": len(expected_claims), "claims_reviewed": len(expected_claims & checked_claims),
                   "claims_with_passages": len(expected_claims & passage_claims),
                   "primary_source_candidates": len(primary_candidates),
                   "primary_sources_reviewed": len(primary_reviewed),
                   "fact_status": fact_status_for_checks(checks)}
            rows.append(row)
        except Exception as exc:
            rows.append({"file": str(path), "error": str(exc), "quality_score": 0})
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "draft_count": len(rows),
              "average_quality_score": round(sum(r.get("quality_score", 0) for r in rows) / len(rows)) if rows else 0,
              "drafts": rows, "publication_allowed": False,
              "note": "Completeness score only; not a truth score. A person must open sources and verify each claim."}
    (REPORTS / "latest-quality-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Research Quality Report", "", f"- Recent drafts checked: {len(rows)} (latest batch, max 5)",
             f"- Average completeness score: {report['average_quality_score']}/100",
             "- Scores measure metadata/completeness only, not factual accuracy.",
             f"- Claims fully supported by exact AI-reviewed passages: {sum(1 for r in rows if r.get('checks', {}).get('every_claim_supported_by_ai_review'))}/{len(rows)}",
             f"- Evidence gate PASS: {sum(1 for r in rows if r.get('checks', {}).get('evidence_gate_pass'))}/{len(rows)}",
             f"- Drafts with at least one retrieved claim passage: {sum(1 for r in rows if r.get('claims_with_passages', 0) > 0)}/{len(rows)}",
             "- Publication allowed: NO", ""]
    for row in rows:
        lines += [f"## {row.get('title') or row['file']}", f"- Completeness: {row.get('quality_score', 0)}/100",
                  f"- Independent review: {row.get('cross_source_status', 'not available')}",
                  f"- Primary-source candidates/reviewed: {row.get('primary_source_candidates', 0)}/{row.get('primary_sources_reviewed', 0)}",
                  f"- Missing fields: {', '.join(row.get('missing_fields', [])) or 'none'}",
                  f"- Fact status: {row.get('fact_status', 'needs inspection')}", ""]
    (REPORTS / "latest-quality-report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Research quality report saved; drafts checked: {len(rows)}; average completeness: {report['average_quality_score']}/100")
if __name__ == "__main__":
    main()
