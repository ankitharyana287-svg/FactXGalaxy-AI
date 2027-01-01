#!/usr/bin/env python3
"""Retry the AI-assisted research cross-check when provider/network errors occur."""
import json, subprocess, sys, time
from pathlib import Path

from research_priority import select_review_candidates

def main():
    attempts = 2
    no_match = 0
    for attempt in range(1, attempts + 1):
        print(f"Research cross-check attempt {attempt}/{attempts}", flush=True)
        result = subprocess.run([sys.executable, "tools/crosscheck_research.py"], check=False)
        unresolved = 0
        recent_drafts = select_review_candidates(Path("research-drafts").glob("*.json"), limit=2)
        for path in recent_drafts:
            try:
                draft = json.loads(path.read_text(encoding="utf-8"))
                review = draft.get("cross_source_review") or {}
                claims = draft.get("claims_to_check", [])
                checks = review.get("claim_checks", [])
                reviewed = {str(x.get("claim", "")).strip() for x in checks if isinstance(x, dict)}
                expected = {str(x).strip() for x in claims if str(x).strip()} if isinstance(claims, list) else set()
                if review.get("status") == "NO_INDEPENDENT_MATCH_FOUND":
                    no_match += 1
                    continue
                if not expected or not expected.issubset(reviewed):
                    unresolved += 1
            except Exception:
                unresolved += 1
        if result.returncode == 0 and unresolved == 0:
            print(f"All available drafts have an evidence assessment; {no_match} have no independent match and remain UNVERIFIED.")
            return 0
        if attempt < attempts:
            print(f"{unresolved} draft(s) still need review; retrying after backoff.", flush=True)
            time.sleep(2 ** attempt)
    print("Cross-check retries exhausted or AI provider unavailable. Drafts remain unverified.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
