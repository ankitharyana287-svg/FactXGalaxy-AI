import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_handoff import quote_is_grounded, all_claims_verified, claim_quote_is_source_grounded
from crosscheck_research import prior_review_is_grounded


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
        passages = {
            "Claim A": [{"url": "https://official.example/a", "exact_passages": ["evidence A here"]}],
            "Claim B": [{"url": "https://official.example/b", "exact_passages": ["evidence B here"]}],
        }
        checks[0]["supporting_source_urls"] = ["https://official.example/a"]
        checks[1]["supporting_source_urls"] = ["https://official.example/b"]
        self.assertTrue(all_claims_verified(claims, checks, passages))

    def test_missing_or_unsupported_claim_blocks_handoff(self):
        claims = ["Claim A", "Claim B"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "evidence A"}]
        self.assertFalse(all_claims_verified(claims, checks, {"Claim A": [{"url": "https://official.example/a", "exact_passages": ["evidence A"]}]}))

    def test_quote_not_in_source_passage_blocks_handoff(self):
        claims = ["Claim A"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "invented quote"}]
        checks[0]["supporting_source_urls"] = ["https://official.example/a"]
        self.assertFalse(all_claims_verified(claims, checks, {"Claim A": [{"url": "https://official.example/a", "exact_passages": ["real source text"]}]}))


    def test_generic_molecule_quote_cannot_verify_water_molecule_claim(self):
        check = {
            "claim": "Do microwaves cause water molecules in food to vibrate and produce heat?",
            "status": "supported",
            "exact_quote": "Microwaves cause molecules in food to vibrate and generate heat.",
            "supporting_source_urls": ["https://official.example/microwave"],
        }
        sources = [{
            "url": "https://official.example/microwave",
            "exact_passages": ["Microwaves cause molecules in food to vibrate and generate heat."]
        }]
        self.assertFalse(claim_quote_is_source_grounded(check, sources))

    def test_water_specific_quote_can_verify_water_molecule_claim(self):
        check = {
            "claim": "Do microwaves cause water molecules in food to rotate and generate heat?",
            "status": "supported",
            "exact_quote": "Microwaves excite molecules inside food such as water which rotate and generate heat.",
            "supporting_source_urls": ["https://official.example/microwave"],
        }
        sources = [{
            "url": "https://official.example/microwave",
            "exact_passages": ["Microwaves excite molecules inside food such as water which rotate and generate heat."]
        }]
        self.assertTrue(claim_quote_is_source_grounded(check, sources))

    def test_quote_from_different_source_cannot_verify_claim(self):
        check = {
            "claim": "Claim A", "status": "supported",
            "exact_quote": "evidence from B",
            "supporting_source_urls": ["https://official.example/a"],
        }
        sources = [
            {"url": "https://official.example/a", "exact_passages": ["unrelated A passage"]},
            {"url": "https://official.example/b", "exact_passages": ["evidence from B"]},
        ]
        self.assertFalse(claim_quote_is_source_grounded(check, sources))

    def test_prior_review_with_generic_water_quote_is_not_reused(self):
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        checks = [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves cause molecules in food to vibrate and generate heat.",
            "supporting_source_urls": ["https://official.example/epa"],
        }]
        passages = {claim: [{
            "url": "https://official.example/epa",
            "exact_passages": ["Microwaves cause molecules in food to vibrate and generate heat."]
        }]}
        self.assertFalse(prior_review_is_grounded([claim], checks, passages))

    def test_prior_review_requires_quote_from_the_cited_source(self):
        claim = "Do microwaves cause water molecules in food to rotate and produce heat?"
        checks = [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves excite molecules such as water which rotate and generate heat.",
            "supporting_source_urls": ["https://official.example/cfs"],
        }]
        passages = {claim: [
            {"url": "https://official.example/epa",
             "exact_passages": ["Microwaves cause molecules in food to vibrate and generate heat."]},
            {"url": "https://official.example/cfs",
             "exact_passages": ["Microwaves excite molecules such as water which rotate and generate heat."]},
        ]}
        self.assertTrue(prior_review_is_grounded([claim], checks, passages))

    def test_prior_review_rejects_quote_at_wrong_source_url(self):
        claim = "Do microwaves cause water molecules in food to rotate and produce heat?"
        checks = [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves excite molecules such as water which rotate and generate heat.",
            "supporting_source_urls": ["https://official.example/epa"],
        }]
        passages = {claim: [
            {"url": "https://official.example/epa",
             "exact_passages": ["Generic molecules vibrate and generate heat."]},
            {"url": "https://official.example/cfs",
             "exact_passages": ["Microwaves excite molecules such as water which rotate and generate heat."]},
        ]}
        self.assertFalse(prior_review_is_grounded([claim], checks, passages))


if __name__ == "__main__":
    unittest.main()
