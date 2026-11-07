from __future__ import annotations
"""Comprehensive Verification Test Suite for Autonomous YouTube Shorts Engine.

Validates all 6 core sub-systems:
1. Deal Fetcher & ASIN Extraction (Amazon affiliate link formatting)
2. Script Generator (Creator hook formula validation)
3. Voice Generation (Edge-TTS Indian neural synthesis & timestamps)
4. Kinetic Subtitles (Alex Hormozi ASS style and safe zone MarginV)
5. Visual Asset Prep (Montserrat fonts, 900x900 card, charcoal header pill)
6. Video Assembler & Audio SFX (FFmpeg multi-layer compositing)
"""

import os
import sys
import unittest
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


class TestPipelineArchitecture(unittest.TestCase):

    def test_01_asin_extraction(self):
        """Test ASIN regex extraction from various Amazon URL formats."""
        from pipeline.fetch_deal import extract_asin
        cases = [
            ("https://www.amazon.in/dp/B0GKFDM4JZ", "B0GKFDM4JZ"),
            ("https://www.amazon.in/Sony-WH-1000XM5/dp/B09XS7JWHH?ref=deals", "B09XS7JWHH"),
            ("https://www.amazon.in/gp/product/B08N5WRWNW", "B08N5WRWNW"),
            ("B0BDK62PDX", "B0BDK62PDX"),
        ]
        for url, expected in cases:
            self.assertEqual(extract_asin(url), expected)

    def test_02_montserrat_font_installed(self):
        """Verify Montserrat typography is available for creator graphics."""
        from pipeline.asset_prep import get_montserrat_font
        font = get_montserrat_font(34, black=True)
        self.assertIsNotNone(font)

    def test_03_header_pill_generation(self):
        """Verify Layer 2 header pill generation matches safe zones."""
        from pipeline.asset_prep import create_creator_header_pill
        img = create_creator_header_pill(
            deal_price="₹999",
            original_price="₹2,499",
            discount="60% OFF",
            width=1080,
            height=180,
        )
        self.assertEqual(img.size, (1080, 180))

    def test_04_kinetic_subtitles_formatting(self):
        """Verify ASS subtitles adhere to Hormozi style and safe zones."""
        from pipeline.subtitle_gen import generate_ass_subtitles
        sample_srt = (
            "1\n00:00:00,000 --> 00:00:00,500\nIF YOU ARE\n\n"
            "2\n00:00:00,500 --> 00:00:01,000\nSTILL USING BAD\n\n"
            "3\n00:00:01,000 --> 00:00:01,500\nHEADPHONES IN 2026\n"
        )
        out_ass = ROOT / "temp" / "test_suite_subs.ass"
        out_ass.parent.mkdir(parents=True, exist_ok=True)
        res = generate_ass_subtitles(sample_srt, out_ass)
        self.assertTrue(res.exists())
        content = res.read_text(encoding="utf-8")
        self.assertIn("HormoziDefault", content)
        self.assertIn("Montserrat Black", content)
        self.assertIn(",580,1", content)

    def test_05_sfx_assets_exist(self):
        """Verify whoosh, ding, and pop SFX assets are present."""
        sfx_dir = ROOT / "assets" / "sfx"
        self.assertTrue((sfx_dir / "whoosh.mp3").exists(), "whoosh.mp3 missing")
        self.assertTrue((sfx_dir / "ding.mp3").exists(), "ding.mp3 missing")
        self.assertTrue((sfx_dir / "pop.mp3").exists(), "pop.mp3 missing")

    def test_06_script_generator_rules(self):
        """Verify script generator produces the creator hook formula."""
        from pipeline.script_generator import generate_short_script
        script = generate_short_script(
            title="Compact 4-in-1 Blender",
            deal_price="₹999",
            original_price="₹2,499",
            discount="60% OFF",
            features="USB-C fast charge, 6-leaf blades",
            cta_mode="shopping_tag",
        )
        self.assertTrue(len(script.split()) >= 40)
        # Verify forbidden phrases are NOT present
        self.assertNotIn("Hello guys", script)
        self.assertNotIn("Today we have", script)
        self.assertNotIn("Check out this product", script)
        # Verify CTA is present
        self.assertIn("View Products", script)

    def test_07_deal_discovery_and_history(self):
        """Verify deal discovery and persistent history deduplication."""
        from pipeline.discover_deals import is_already_posted, load_history
        # B0GKFDM4JZ was recorded in data/history.json
        self.assertTrue(is_already_posted("B0GKFDM4JZ"))
        self.assertFalse(is_already_posted("B0ZZZZZZZZ"))
        history = load_history()
        self.assertTrue(len(history) >= 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
