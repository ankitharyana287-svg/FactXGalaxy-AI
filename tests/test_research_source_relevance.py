import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from crosscheck_research import named_anchors, source_matches_topic, retrieve_passages


class ResearchSourceRelevanceTests(unittest.TestCase):
    def test_named_brand_anchor_is_detected(self):
        self.assertEqual(named_anchors("Pika AI: Real Magic ya Sirf Hype?"), {"pika"})

    def test_unrelated_asterobiology_article_is_rejected_for_pika_topic(self):
        topic = "Pika AI: Real Magic ya Sirf Hype?"
        anchors = named_anchors(topic)
        body = "NASA and researchers discuss biosignatures and chemical complexity on Mars."
        self.assertFalse(source_matches_topic(
            "How will we know when we found life beyond Earth?", body, topic, anchors
        ))

    def test_article_mentioning_topic_is_accepted(self):
        topic = "Pika AI: Real Magic ya Sirf Hype?"
        anchors = named_anchors(topic)
        body = "Pika AI can generate short clips from text prompts."
        self.assertTrue(source_matches_topic("A guide to AI video", body, topic, anchors))

    def test_lizard_food_short_does_not_match_unrelated_baboon_article(self):\n        topic = "What Happens If a Lizard Falls Into Your Food? #shorts #science #documentary"\n        anchors = named_anchors(topic)\n        self.assertEqual(anchors, {"lizard"})\n        body = ("Two baboons repeatedly gave up easy food rewards in favor of more challenging tasks. "\n                "The study discusses animal curiosity and learning.")\n        self.assertFalse(source_matches_topic(\n            "Scientists discover a surprisingly human trait in baboons", body, topic, anchors\n        ))\n\n    def test_passage_without_topic_anchor_is_not_retrieved(self):
        topic = "Pika AI: Real Magic ya Sirf Hype?"
        anchors = named_anchors(topic)
        text = ("Pika AI creates videos from prompts. "
                "Living organisms are highly organized and complex, with unusual chemical complexity.")
        passages = retrieve_passages(
            "Pika AI creates realistic human motion", text,
            anchors=anchors, topic_words={"pika", "video", "prompt"}
        )
        self.assertFalse(any("organisms" in p for p in passages))


if __name__ == "__main__":
    unittest.main()
