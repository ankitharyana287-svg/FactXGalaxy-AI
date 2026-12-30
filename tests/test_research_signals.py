import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_signals import language_hint, review_flags

class ResearchSignalsTests(unittest.TestCase):
    def test_hindi_script_hint(self):
        self.assertEqual(language_hint("नई खोज विज्ञान"), "Hindi_or_Devanagari")

    def test_english_script_hint(self):
        self.assertEqual(language_hint("New science discovery"), "English_or_Latin")

    def test_contradiction_is_flagged(self):
        draft = {"cross_source_review": {"status": "CONFLICTING", "claim_checks": []}}
        self.assertIn("sources_conflict", review_flags(draft))

    def test_contradicted_claim_is_flagged(self):
        draft = {"claims_to_check": ["Claim A"], "cross_source_review": {
            "status": "MIXED", "claim_checks": [{"claim": "Claim A", "status": "contradicted"}],
            "independent_sources": [{"url": "https://example.org"}]
        }}
        self.assertIn("claim_contradicted", review_flags(draft))

    def test_missing_claim_review_is_flagged(self):
        draft = {"claims_to_check": ["Claim A", "Claim B"], "cross_source_review": {
            "claim_checks": [{"claim": "Claim A", "status": "supported"}],
            "independent_sources": [{"url": "https://example.org"}]
        }}
        self.assertIn("claims_missing_review", review_flags(draft))

if __name__ == '__main__':
    unittest.main()
