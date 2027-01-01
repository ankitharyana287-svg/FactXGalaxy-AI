import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_handoff import collect_reviewed_sources


class ReviewedSourceAggregationTests(unittest.TestCase):
    def test_keeps_primary_sources_out_of_independent_evidence(self):
        review = {
            "independent_sources": [
                {"url": "https://reuters.com/story", "domain": "reuters.com"},
                {"url": "https://bbc.com/story", "domain": "bbc.com"},
            ],
            "primary_sources_reviewed": [
                {"url": "https://nasa.gov/report", "domain": "nasa.gov"},
            ],
        }
        independent, primary, reviewed = collect_reviewed_sources(review)
        self.assertEqual(len(independent), 2)
        self.assertEqual(len(primary), 1)
        self.assertEqual(len(reviewed), 3)
        self.assertEqual({x["domain"] for x in independent}, {"reuters.com", "bbc.com"})
        self.assertNotIn("nasa.gov", {x["domain"] for x in independent})

    def test_deduplicates_same_url_across_roles(self):
        row = {"url": "https://nasa.gov/report", "domain": "nasa.gov"}
        independent, primary, reviewed = collect_reviewed_sources({
            "independent_sources": [row],
            "primary_sources_reviewed": [row],
        })
        self.assertEqual(len(independent), 1)
        self.assertEqual(len(primary), 1)
        self.assertEqual(len(reviewed), 1)

    def test_rejects_invalid_rows_and_non_lists(self):
        independent, primary, reviewed = collect_reviewed_sources({
            "independent_sources": [{"url": "http://example.com"} , None],
            "primary_sources_reviewed": None,
        })
        self.assertEqual((independent, primary, reviewed), ([], [], []))


if __name__ == "__main__":
    unittest.main()
