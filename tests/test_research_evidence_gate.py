import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from research_handoff import quote_is_grounded, all_claims_verified, claim_quote_is_source_grounded
from crosscheck_research import prior_review_is_grounded, annotate_claim_corroboration, claim_quote_is_semantically_specific, retrieve_passages
from research_priority import prioritize
from research_quality import water_molecule_quote_supports_claim, fact_status_for_checks


class ResearchEvidenceGateTests(unittest.TestCase):
    def test_evidence_pass_is_not_mislabeled_as_human_approval(self):
        self.assertEqual(
            fact_status_for_checks({"evidence_gate_pass": True}),
            "RESEARCH EVIDENCE PASS — human review required before publication",
        )

    def test_failed_evidence_gate_remains_unverified(self):
        self.assertEqual(
            fact_status_for_checks({"evidence_gate_pass": False}),
            "UNVERIFIED — evidence requirements not met",
        )

    def test_exact_quote_must_appear_in_retrieved_passage(self):
        self.assertTrue(quote_is_grounded("A telescope found a planet", [
            "Researchers said: A telescope found a planet around a distant star."
        ]))

    def test_unretrieved_quote_is_rejected(self):
        self.assertFalse(quote_is_grounded("A telescope found ten planets", [
            "A telescope found a planet around a distant star."
        ]))

    def test_every_claim_must_have_exact_supported_quote(self):
        claims = [
            "NASA researchers report a telescope discovered a planet",
            "NOAA researchers measure ocean temperature changes",
        ]
        checks = [
            {"claim": claims[0], "status": "supported", "exact_quote": "NASA telescope discovered a planet"},
            {"claim": claims[1], "status": "supported", "exact_quote": "NOAA measures ocean temperature changes"},
        ]
        passages = {
            claims[0]: [
                {"url": "https://nasa.gov/a", "exact_passages": ["NASA telescope discovered a planet around a distant star"]},
                {"url": "https://nature.com/a", "exact_passages": ["Independent telescope observations confirmed a planet"]},
            ],
            claims[1]: [
                {"url": "https://noaa.gov/b", "exact_passages": ["NOAA measures ocean temperature changes across regions"]},
                {"url": "https://reuters.com/b", "exact_passages": ["Ocean temperature changes were measured by researchers"]},
            ],
        }
        checks[0]["supporting_source_urls"] = ["https://nasa.gov/a"]
        checks[1]["supporting_source_urls"] = ["https://noaa.gov/b"]
        self.assertTrue(all_claims_verified(claims, checks, passages))

    def test_missing_or_unsupported_claim_blocks_handoff(self):
        claims = ["Claim A", "Claim B"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "evidence A"}]
        self.assertFalse(all_claims_verified(claims, checks, {"Claim A": [{"url": "https://nasa.gov/a", "exact_passages": ["evidence A"]}]}))

    def test_quote_not_in_source_passage_blocks_handoff(self):
        claims = ["Claim A"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "invented quote"}]
        checks[0]["supporting_source_urls"] = ["https://nasa.gov/a"]
        self.assertFalse(all_claims_verified(claims, checks, {"Claim A": [{"url": "https://nasa.gov/a", "exact_passages": ["real source text"]}]}))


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
            "supporting_source_urls": ["https://nasa.gov/a"],
        }
        sources = [
            {"url": "https://nasa.gov/a", "exact_passages": ["unrelated A passage"]},
            {"url": "https://noaa.gov/b", "exact_passages": ["evidence from B"]},
        ]
        self.assertFalse(claim_quote_is_source_grounded(check, sources))

    def test_prior_review_with_generic_water_quote_is_not_reused(self):
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        checks = [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves cause molecules in food to vibrate and generate heat.",
            "supporting_source_urls": ["https://epa.gov"],
        }]
        passages = {claim: [{
            "url": "https://epa.gov",
            "exact_passages": ["Microwaves cause molecules in food to vibrate and generate heat."]
        }]}
        self.assertFalse(prior_review_is_grounded([claim], checks, passages))

    def test_prior_review_requires_quote_from_the_cited_source(self):
        claim = "Do microwaves cause water molecules in food to rotate and produce heat?"
        checks = [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves excite molecules such as water which rotate and generate heat.",
            "supporting_source_urls": ["https://cfs.gov.hk", "https://fda.gov"],
        }]
        passages = {claim: [
            {"url": "https://epa.gov",
             "exact_passages": ["Microwaves cause molecules in food to vibrate and generate heat."]},
            {"url": "https://cfs.gov.hk",
             "exact_passages": ["Microwaves excite molecules such as water which rotate and generate heat."]},
            {"url": "https://fda.gov",
             "exact_passages": ["Microwaves excite water molecules which rotate and generate heat."]},
        ]}
        self.assertTrue(prior_review_is_grounded([claim], checks, passages))

    def test_prior_review_rejects_quote_at_wrong_source_url(self):
        claim = "Do microwaves cause water molecules in food to rotate and produce heat?"
        checks = [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves excite molecules such as water which rotate and generate heat.",
            "supporting_source_urls": ["https://epa.gov"],
        }]
        passages = {claim: [
            {"url": "https://epa.gov",
             "exact_passages": ["Generic molecules vibrate and generate heat."]},
            {"url": "https://cfs.gov.hk",
             "exact_passages": ["Microwaves excite molecules such as water which rotate and generate heat."]},
        ]}
        self.assertFalse(prior_review_is_grounded([claim], checks, passages))

    def test_generic_water_quote_is_replaced_with_verbatim_water_specific_source(self):
        from crosscheck_research import repair_claim_quotes_from_passages
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        review = {"overall_status": "CORROBORATED", "claim_checks": [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves cause molecules in food to vibrate and generate heat.",
            "supporting_source_urls": ["https://example.org/epa"],
        }]}
        passages = [{"claim": claim, "sources": [
            {"url": "https://example.org/epa", "exact_passages": [
                "Microwaves cause molecules in food to vibrate and generate heat."]},
            {"url": "https://example.org/cfs", "exact_passages": [
                "Microwaves excite molecules inside food such as water and fat which rotate and collide with each other and generate heat."]},
        ]}]
        repaired = repair_claim_quotes_from_passages(review, passages)
        check = repaired["claim_checks"][0]
        self.assertEqual(check["status"], "supported")
        self.assertEqual(check["supporting_source_urls"], ["https://example.org/cfs"])
        self.assertIn("water", check["exact_quote"].lower())
        self.assertIn("molecules", check["exact_quote"].lower())

    def test_claim_is_not_supported_when_no_specific_passage_exists(self):
        from crosscheck_research import repair_claim_quotes_from_passages
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        review = {"overall_status": "CORROBORATED", "claim_checks": [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwaves cause molecules in food to vibrate and generate heat.",
            "supporting_source_urls": ["https://example.org/epa"],
        }]}
        passages = [{"claim": claim, "sources": [
            {"url": "https://example.org/epa", "exact_passages": [
                "Microwaves cause molecules in food to vibrate and generate heat."]},
        ]}]
        repaired = repair_claim_quotes_from_passages(review, passages)
        self.assertEqual(repaired["claim_checks"][0]["status"], "not_mentioned")
        self.assertEqual(repaired["overall_status"], "MIXED")

    def test_inside_out_myth_is_supported_by_exact_negative_source_quote(self):
        from crosscheck_research import repair_claim_quotes_from_passages
        claim = "Do microwave ovens cook food from the inside out?"
        quote = "Contrary to popular belief, microwave technology does not cook food from the inside out."
        review = {"overall_status": "CORROBORATED", "claim_checks": [{
            "claim": claim, "status": "not_mentioned", "exact_quote": "",
            "supporting_source_urls": [],
        }]}
        passages = [{"claim": claim, "sources": [{
            "url": "https://www.pubs.ext.vt.edu/FST/FST-324/FST-324.html",
            "exact_passages": [quote],
        }]}]
        repaired = repair_claim_quotes_from_passages(review, passages)
        check = repaired["claim_checks"][0]
        self.assertEqual(check["status"], "supported")
        self.assertEqual(check["exact_quote"], quote)
        self.assertEqual(check["supporting_source_urls"], [
            "https://www.pubs.ext.vt.edu/FST/FST-324/FST-324.html"
        ])

    def test_inside_out_claim_rejects_quote_without_negation(self):
        from crosscheck_research import claim_quote_is_semantically_specific
        claim = "Do microwave ovens cook food from the inside out?"
        self.assertFalse(claim_quote_is_semantically_specific(
            claim, "Microwave technology cooks food from the inside out."
        ))
        self.assertTrue(claim_quote_is_semantically_specific(
            claim, "Microwave technology does not cook food from the inside out."
        ))

    def test_quote_from_wrong_url_is_repaired_to_actual_source(self):
        from crosscheck_research import repair_claim_quotes_from_passages
        claim = "Does a magnetron inside a microwave oven produce microwaves?"
        review = {"overall_status": "CORROBORATED", "claim_checks": [{
            "claim": claim, "status": "supported",
            "exact_quote": "Microwave ovens convert electricity to produce microwaves using a magnetron.",
            "supporting_source_urls": ["https://example.org/wrong"],
        }]}
        passages = [{"claim": claim, "sources": [
            {"url": "https://example.org/right", "exact_passages": [
                "Microwave ovens produce short radio waves (microwaves) using a magnetron."]},
        ]}]
        repaired = repair_claim_quotes_from_passages(review, passages)
        self.assertEqual(repaired["claim_checks"][0]["supporting_source_urls"], ["https://example.org/right"])


    def test_two_unrelated_passages_do_not_count_as_independent_corroboration(self):
        from research_handoff import claim_has_two_independent_domains
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        sources = [
            {"url": "https://epa.gov/microwave", "exact_passages": [
                "Microwave ovens use electromagnetic waves that penetrate food."
            ]},
            {"url": "https://nature.com/article", "exact_passages": [
                "A study of food packaging materials reported improved shelf life."
            ]},
        ]
        self.assertFalse(claim_has_two_independent_domains(claim, sources))

    def test_claim_specific_passages_from_two_domains_can_corroborate(self):
        from research_handoff import claim_has_two_independent_domains
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        sources = [
            {"url": "https://cfs.gov.hk/microwave", "exact_passages": [
                "Microwaves excite water molecules which rotate and generate heat."
            ]},
            {"url": "https://epa.gov/microwave", "exact_passages": [
                "Water molecules in food vibrate and generate heat when exposed to microwaves."
            ]},
        ]
        self.assertTrue(claim_has_two_independent_domains(claim, sources))

    def test_single_source_per_claim_cannot_pass_final_evidence_gate(self):
        claims = ["Claim A"]
        checks = [{"claim": "Claim A", "status": "supported", "exact_quote": "evidence A",
                   "supporting_source_urls": ["https://nasa.gov/a"]}]
        passages = {"Claim A": [{"url": "https://nasa.gov/a",
                                 "exact_passages": ["evidence A appears here"]}]}
        self.assertFalse(all_claims_verified(claims, checks, passages))

    def test_two_distinct_domains_per_claim_can_pass_corroboration_gate(self):
        claim = "NASA research reports evidence about lunar water"
        passages = [{"claim": claim, "sources": [
            {"url": "https://nasa.gov/a", "exact_passages": ["NASA research reports evidence about lunar water"]},
            {"url": "https://nature.com/a", "exact_passages": ["Independent evidence about lunar water research"]},
        ]}]
        review = {"overall_status": "CORROBORATED", "claim_checks": [
            {"claim": claim, "status": "supported"}
        ]}
        result = annotate_claim_corroboration(review, passages)
        self.assertTrue(result["all_claims_corroborated_by_two_domains"])
        self.assertEqual(result["overall_status"], "CORROBORATED")

    def test_corrob_status_downgraded_when_only_one_domain_per_claim(self):
        claim = "Claim A"
        passages = [{"claim": claim, "sources": [
            {"url": "https://nasa.gov/a", "exact_passages": ["evidence A appears here"]},
        ]}]
        review = {"overall_status": "CORROBORATED", "claim_checks": [
            {"claim": claim, "status": "supported"}
        ]}
        result = annotate_claim_corroboration(review, passages)
        self.assertFalse(result["all_claims_corroborated_by_two_domains"])
        self.assertEqual(result["overall_status"], "INSUFFICIENT")



    def test_magnetron_claim_rejects_sources_that_only_mention_microwaves(self):
        claim = "Does a magnetron inside a microwave oven produce microwaves?"
        self.assertFalse(claim_quote_is_semantically_specific(claim, "Microwave ovens use electromagnetic waves to heat food."))
        self.assertTrue(claim_quote_is_semantically_specific(claim, "A magnetron generates microwaves inside a microwave oven."))

    def test_higher_water_content_claim_needs_comparative_heating_evidence(self):
        claim = "Does higher water content make foods cook faster in a microwave?"
        self.assertFalse(claim_quote_is_semantically_specific(claim, "Microwaves excite water molecules and generate heat."))
        self.assertTrue(claim_quote_is_semantically_specific(claim, "Foods with higher water content generally cook faster during microwave heating."))

    def test_shape_size_fat_sugar_claim_needs_all_four_factors(self):
        claim = "Do food shape, size, fat content and sugar content affect microwave heating rate?"
        self.assertFalse(claim_quote_is_semantically_specific(claim, "Food composition affects microwave heating rate."))
        self.assertTrue(claim_quote_is_semantically_specific(claim, "Food shape, size, fat content and sugar content affect microwave heating rate."))

    def test_passage_retrieval_drops_topic_related_but_claim_irrelevant_sentences(self):
        claim = "Does a magnetron inside a microwave oven produce microwaves?"
        passages = retrieve_passages(claim, "Microwave ovens heat food using electromagnetic waves. A magnetron generates microwaves inside the oven.")
        self.assertEqual(passages, ["A magnetron generates microwaves inside the oven."])

    def test_water_molecule_rotation_and_temperature_rise_is_valid_exact_evidence(self):
        claim = "Do microwaves cause water molecules in food to vibrate and produce heat?"
        quote = ("When this energy comes in contact with food, the absorbed energy causes "
                 "the water molecules in the food to rotate. This movement causes friction "
                 "between the molecules and produces a rapid rise in temperature.")
        self.assertTrue(claim_quote_is_semantically_specific(claim, quote))

    def test_shape_size_fat_sugar_can_match_adjacent_exact_sentences(self):
        claim = "Do food shape, size, fat content and sugar content affect microwave heating rate?"
        quote = ("When microwave cooking, the amount, size, and shape, starting temperature, "
                 "composition, and density of the food affect cooking results. Foods high in "
                 "fat and sugar will reach a higher temperature and will heat faster than other foods.")
        self.assertTrue(claim_quote_is_semantically_specific(claim, quote))
        self.assertTrue(any(quote == p for p in retrieve_passages(claim, quote)))

    def test_inside_out_myth_can_be_supported_by_explicit_no_answer(self):
        claim = "Do microwave ovens cook food from the inside out?"
        self.assertTrue(claim_quote_is_semantically_specific(
            claim, "Do microwaves cook food from the inside out? No. Microwaves penetrate the food to a depth of 1 to 1.5 inches."
        ))

    def test_penetration_and_conduction_claim_needs_both_mechanisms(self):
        claim = "Do microwaves penetrate food to a limited depth, with the remaining heat spreading by conduction?"
        self.assertTrue(claim_quote_is_semantically_specific(
            claim, "Microwaves penetrate the food to a depth of 1 to 1.5 inches. In thicker pieces of food, the microwaves don't reach the center. That area would cook by conduction of heat from the outer areas of the food into the middle."
        ))
        self.assertFalse(claim_quote_is_semantically_specific(
            claim, "Microwaves penetrate food to a limited depth."
        ))


    def test_explicit_research_priority_beats_newer_unrelated_draft(self):
        import json
        import os
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            low = Path(folder) / "recent-unrelated.json"
            high = Path(folder) / "focused-evidence.json"
            low.write_text(json.dumps({"force_research_review": True, "research_priority": 0}), encoding="utf-8")
            high.write_text(json.dumps({"force_research_review": True, "research_priority": 100}), encoding="utf-8")
            os.utime(low, (200, 200))
            os.utime(high, (100, 100))
            self.assertEqual(prioritize([low, high])[0], high)


    def test_quality_gate_accepts_temperature_rise_as_heat_evidence(self):
        claim = "Do microwaves cause water molecules in food to rotate and generate heat?"
        quote = ("The absorbed energy causes the water molecules in food to rotate. "
                 "This movement causes friction and produces a rapid rise in temperature.")
        self.assertTrue(water_molecule_quote_supports_claim(claim, quote))

    def test_quality_gate_rejects_water_motion_without_thermal_effect(self):
        claim = "Do microwaves cause water molecules in food to rotate and generate heat?"
        self.assertFalse(water_molecule_quote_supports_claim(
            claim, "Water molecules rotate in an alternating electromagnetic field."
        ))

if __name__ == "__main__":
    unittest.main()
