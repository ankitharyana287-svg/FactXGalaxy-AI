#!/usr/bin/env python3
"""Retry the AI-assisted research cross-check when provider/network errors occur."""
import json, subprocess, sys, time
from pathlib import Path

def main():
    attempts = 3
    for attempt in range(1, attempts + 1):
        print(f"Research cross-check attempt {attempt}/{attempts}", flush=True)
        result = subprocess.run([sys.executable, "tools/crosscheck_research.py"], check=False)
        unresolved = 0
        for path in Path("research-drafts").glob("*.json"):
            try:
                draft = json.loads(path.read_text(encoding="utf-8"))
                review = draft.get("cross_source_review") or {}
                claims = draft.get("claims_to_check", [])
                checks = review.get("claim_checks", [])
                reviewed = {str(x.get("claim", "")).strip() for x in checks if isinstance(x, dict)}
                expected = {str(x).strip() for x in claims if str(x).strip()} if isinstance(claims, list) else set()
                statuses = {str(x.get("claim", "")).strip(): x.get("status") for x in checks if isinstance(x, dict)}
                if (not expected or not expected.issubset(reviewed) or review.get("status") != "CORROBORATED"
                        or any(statuses.get(claim) != "supported" for claim in expected)):
                    unresolved += 1
            except Exception:
                unresolved += 1
        if result.returncode == 0 and unresolved == 0:
            print("All available drafts have a claim-level review.")
            return 0
        if attempt < attempts:
            print(f"{unresolved} draft(s) still need review; retrying after backoff.", flush=True)
            time.sleep(2 ** attempt)
    print("Cross-check retries exhausted or AI provider unavailable. Drafts remain unverified.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
