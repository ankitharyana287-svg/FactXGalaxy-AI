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

    def test_lizard_food_short_does_not_match_unrelated_baboon_article(self):
        topic = "What Happens If a Lizard Falls Into Your Food? #shorts #science #documentary"
        anchors = named_anchors(topic)
        self.assertEqual(anchors, {"lizard"})
        body = ("Two baboons repeatedly gave up easy food rewards in favor of more challenging tasks. "
                "The study discusses animal curiosity and learning.")
        self.assertFalse(source_matches_topic(
            "Scientists discover a surprisingly human trait in baboons", body, topic, anchors
        ))

    def test_invisible_air_topic_rejects_far_uvc_article(self):
        topic = ("Invisible Air Mein Kya Chhipa Hai? Hawa ek gas mixture hai. "
                 "Fractional distillation separates nitrogen oxygen and argon.")
        anchors = named_anchors("Invisible Air Mein Kya Chhipa Hai?")
        body = ("Far-UVC invisible light could make indoor air safer. "
                "The article discusses ultraviolet lamps and airborne pathogens.")
        self.assertFalse(source_matches_topic(
            "This invisible light could make indoor air safer", body, topic, anchors
        ))

    def test_claim_passage_after_large_navigation_prefix_is_retrieved(self):
        claim = "JNTO says passengers should refrain from talking on the phone while on the train."
        long_page = ("Navigation and footer content. " * 1400) + (
            "One of the rules you should follow is that, if possible, "
            "refrain from talking on the phone while on the train."
        )
        passages = retrieve_passages(claim, long_page, anchors={"japan"}, topic_words={"train", "phone"})
        self.assertTrue(any("refrain from talking on the phone" in p for p in passages))


    def test_psychology_claims_match_their_primary_research_passages(self):
        claims = (
            "Does nonconscious mimicry cause people to adopt interaction partners postures and mannerisms?",
            "Does social exclusion activate brain regions also associated with physical pain?",
            "Can brain activity predict a simple choice before a person becomes consciously aware of it?"
        )
        bodies = (
            "The chameleon effect refers to nonconscious mimicry of the postures, mannerisms, facial expressions and other behaviors of interaction partners.",
            "A neuroimaging study examined social exclusion and whether the brain bases of social pain are similar to those of physical pain.",
            "We found that the outcome of a decision can be encoded in brain activity up to 10 seconds before it enters awareness."
        )
        for claim, body in zip(claims, bodies):
            self.assertTrue(retrieve_passages(claim, body))

    def test_passage_without_topic_anchor_is_not_retrieved(self):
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
