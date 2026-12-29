import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_intelligence import similarity, video_id, normalize


class ResearchIntelligenceTests(unittest.TestCase):
    def test_punctuation_does_not_change_title_identity(self):
        self.assertEqual(normalize("NASA discovers an exoplanet!"), normalize("NASA discovers an exoplanet"))

    def test_similar_titles_score_high(self):
        self.assertGreaterEqual(similarity("NASA discovers a new exoplanet", "NASA discovers a new exoplanet!"), 0.95)

    def test_unrelated_topics_score_low(self):
        self.assertLess(similarity("NASA space telescope discovery", "India cricket match highlights"), 0.2)

    def test_hindi_title_normalization(self):
        self.assertEqual(normalize("नई खोज: विज्ञान!"), normalize("नई खोज विज्ञान"))

    def test_youtube_video_id_extraction(self):
        self.assertEqual(video_id("https://www.youtube.com/watch?v=AbCd1234"), "AbCd1234")
        self.assertEqual(video_id("https://youtu.be/AbCd1234"), "AbCd1234")


if __name__ == "__main__":
    unittest.main()
