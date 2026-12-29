import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_intelligence import similarity, video_id, normalize
from research_topic_sources import terms, publisher_domain
from crosscheck_research import domain
from crosscheck_research import retrieve_passages


class ResearchIntelligenceTests(unittest.TestCase):
    def test_punctuation_does_not_change_title_identity(self):
        self.assertEqual(normalize("NASA discovers an exoplanet!"), normalize("NASA discovers an exoplanet"))

    def test_similar_titles_score_high(self):
        self.assertGreaterEqual(similarity("NASA discovers a new exoplanet", "NASA discovers a new exoplanet!"), 0.95)

    def test_unrelated_topics_score_low(self):
        self.assertLess(similarity("NASA space telescope discovery", "India cricket match highlights"), 0.2)

    def test_hindi_title_normalization(self):
        self.assertEqual(normalize("नई खोज: विज्ञान!"), normalize("नई खोज विज्ञान"))

    def test_topic_query_terms_ignore_common_words(self):
        self.assertIn("telescope", terms("NASA telescope discovery about space"))
        self.assertNotIn("about", terms("NASA telescope discovery about space"))

    def test_publisher_allowlist(self):
        self.assertEqual(publisher_domain("https://www.nasa.gov/news/example"), "nasa.gov")
        self.assertEqual(publisher_domain("https://example.com/news"), "")

    def test_google_news_wrapper_is_not_treated_as_publisher(self):
        self.assertEqual(domain("https://news.google.com/rss/articles/example"), "google-news-wrapper")

    def test_retrieves_exact_matching_source_sentence(self):
        text = "A telescope discovered a new planet around a distant star. Researchers published the study this week."
        passages = retrieve_passages("telescope discovered new planet", text)
        self.assertTrue(any("discovered a new planet" in p for p in passages))

    def test_youtube_video_id_extraction(self):
        self.assertEqual(video_id("https://www.youtube.com/watch?v=AbCd1234"), "AbCd1234")
        self.assertEqual(video_id("https://youtu.be/AbCd1234"), "AbCd1234")


if __name__ == "__main__":
    unittest.main()
