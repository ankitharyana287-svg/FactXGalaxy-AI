import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_handoff import quote_is_grounded, all_claims_verified


class ResearchEvidenceGateTests(unittest.TestCase):
    def test_exact_quote_must_appear_in_retrieved_passage(self):
        self.assertTrue(quote_is_grounded("A telescope found a planet", [
            "Researchers said: A telescope found a planet around a distant star."
        ]))

    def test_unretrieved_quote_is_rejected(self):
        self.assertFalse(quote_is_grounded("A telescope found ten planets", [
            "A telescope found a planet around a distant star."
        ]))

    def test_every_claim_must_have_exact_supported_quote(self):
        claims = ["Claim A", "Claim B"]
        checks = [
            {"claim": "Claim A", "status": "supported", "exact_quote": "evidence A"},
            {"claim": "Claim B", "status": "supported", "exact_quote": "evidence B"},
        ]
        passages = {"Claim A": ["evidence A here"], "Claim B": ["evidence B here"]}
        self.assertTrue(all_claims_verified(claims, checks, passages))

    def test_missing_or_unsupported_claim_blocks_handoff(self):
        claims = ["Claim A", "Claim B"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "evidence A"}]
        self.assertFalse(all_claims_verified(claims, checks, {"Claim A": ["evidence A"]}))

    def test_quote_not_in_source_passage_blocks_handoff(self):
        claims = ["Claim A"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "invented quote"}]
        self.assertFalse(all_claims_verified(claims, checks, {"Claim A": ["real source text"]}))


if __name__ == "__main__":
    unittest.main()
