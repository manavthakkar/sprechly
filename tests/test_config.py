import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import config


class ConfigExtractionTests(unittest.TestCase):
    def test_server_reexports_config_values(self):
        self.assertEqual(server.ROOT, config.ROOT)
        self.assertEqual(server.CACHE_DIR, config.CACHE_DIR)
        self.assertEqual(server.LIBRARY_DIR, config.LIBRARY_DIR)
        self.assertEqual(server.STATS_PATH, config.STATS_PATH)
        self.assertEqual(server.VOCAB_DECK_CARDS_DIR, config.VOCAB_DECK_CARDS_DIR)
        self.assertEqual(server.SUPPORTED_VOICE_OPTIONS, config.SUPPORTED_VOICE_OPTIONS)
        self.assertEqual(server.DEFAULT_VOICE_INSTRUCTIONS, config.DEFAULT_VOICE_INSTRUCTIONS)

    def test_server_library_dir_patch_point_still_controls_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                self.assertEqual(
                    server.saved_item_path("demo"),
                    library_dir / "demo" / "item.json",
                )

    def test_server_vocab_cards_dir_patch_point_still_controls_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                self.assertEqual(
                    server.vocab_deck_card_path("card-12345678"),
                    cards_dir / "card-12345678.json",
                )


if __name__ == "__main__":
    unittest.main()
