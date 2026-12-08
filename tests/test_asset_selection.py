import re
import unittest

from add_payload import suggest_asset_pattern
from update_payloads import select_asset


def assets(*names):
    return [{"name": n} for n in names]


class AssetSelectionTests(unittest.TestCase):
    NEXHEN = assets("nexHEN-PS4.bin", "nexHEN-PS4.elf", "nexHEN-PS5.elf")

    def test_prefers_ps5_build_over_earlier_ps4_assets(self):
        self.assertEqual(select_asset(self.NEXHEN, "nexHEN")["name"], "nexHEN-PS5.elf")

    def test_asset_pattern_overrides_ranking(self):
        choices = assets("payload.elf", "payload-lite.bin")
        self.assertEqual(select_asset(choices, "payload")["name"], "payload.elf")
        chosen = select_asset(choices, "payload", asset_pattern=r"lite\.bin$")
        self.assertEqual(chosen["name"], "payload-lite.bin")

    def test_no_usable_asset(self):
        self.assertIsNone(select_asset(assets("source.tar.gz"), "x"))

    def test_suggested_pattern_matches_only_the_selected_asset(self):
        pattern = suggest_asset_pattern("nexHEN-PS5.elf", self.NEXHEN)
        self.assertEqual(pattern, r"PS5\.elf$")
        matches = [a["name"] for a in self.NEXHEN if re.search(pattern, a["name"], re.IGNORECASE)]
        self.assertEqual(matches, ["nexHEN-PS5.elf"])
        zips = assets("Menu-universal-standalone.zip", "Menu-universal-etahen.zip")
        self.assertEqual(suggest_asset_pattern("Menu-universal-standalone.zip", zips), r"standalone\.zip$")


if __name__ == "__main__":
    unittest.main()
