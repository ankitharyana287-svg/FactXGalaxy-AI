import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AITeamCoverageTests(unittest.TestCase):
    def test_missing_optional_keys_are_reported_as_partial_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            brief = Path(tmp) / "brief.json"
            output = Path(tmp) / "review.md"
            brief.write_text(json.dumps({
                "title": "Test topic",
                "hook": "Test hook",
                "voiceover": "Test narration",
                "key_points": ["A test claim"],
                "sources": ["https://example.org"]
            }), encoding="utf-8")

            env = os.environ.copy()
            for key in (
                "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL",
                "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL",
                "FACTXGALAXY_GEMINI_KEY", "GEMINI_API_KEY",
                "GOOGLE_API_KEY", "GEMINI_MODEL",
                "LLAMA_API_KEY", "LLAMA_BASE_URL", "LLAMA_MODEL"
            ):
                env.pop(key, None)

            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "ai_team.py"),
                 str(brief), "--output", str(output)],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=20
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = output.read_text(encoding="utf-8")
            self.assertIn("Status: PARTIAL", report)
            self.assertIn("Providers completed: 0/4", report)
            self.assertIn("Gemini — primary research review", report)
            self.assertIn("OpenAI — backup script/editorial review", report)
            self.assertIn("Claude — editorial review", report)
            self.assertIn("Meta Llama — independent second opinion", report)
            self.assertIn("missing provider reviews are not counted as passes", report)


if __name__ == "__main__":
    unittest.main()
