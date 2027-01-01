import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_priority import select_review_candidates


class ResearchCandidateSelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_excludes_passed_and_selects_two_unreviewed_before_failed(self):
        passed = self.write("passed.json", {
            "research_priority": 1000,
            "claims_to_check": ["A"],
            "cross_source_review": {
                "status": "CORROBORATED",
                "all_claims_corroborated_by_two_domains": True,
                "checked_at": "now",
                "claim_checks": [{"claim": "A", "status": "supported"}],
            },
        })
        failed = self.write("failed-forced.json", {
            "force_research_review": True, "research_priority": 100,
            "cross_source_review": {"status": "INSUFFICIENT", "checked_at": "yesterday"},
        })
        fresh1 = self.write("fresh1.json", {"research_priority": 1})
        fresh2 = self.write("fresh2.json", {"research_priority": 2})
        selected = select_review_candidates([passed, failed, fresh1, fresh2], limit=2)
        self.assertEqual(set(selected), {fresh1, fresh2})
        self.assertNotIn(passed, selected)
        self.assertNotIn(failed, selected)

    def test_failed_drafts_fill_slots_only_after_unreviewed_are_exhausted(self):
        failed = self.write("failed.json", {
            "cross_source_review": {"status": "MIXED", "checked_at": "yesterday"}
        })
        fresh = self.write("fresh.json", {})
        selected = select_review_candidates([failed, fresh], limit=2)
        self.assertEqual(selected[0], fresh)
        self.assertEqual(set(selected), {fresh, failed})


if __name__ == "__main__":
    unittest.main()
