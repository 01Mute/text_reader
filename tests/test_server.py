import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from manga_reviewer import server
from manga_reviewer.ingest import write_manifest


class ServerConfigTests(unittest.TestCase):
    def test_config_from_work_id_uses_manifest_paths(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            manifest_dir = root / "data_processed" / "manga" / "work_001"
            manifest = {
                "work_id": "work_001",
                "paths": {
                    "pages": "data_processed/manga/work_001/manga_pages.jsonl",
                    "dialogue_candidates": "data_processed/manga/work_001/manga_dialogue_candidates.jsonl",
                    "dialogues_verified": "data_processed/manga/work_001/manga_dialogues_verified.jsonl",
                    "characters": "characters/work_001/characters.jsonl",
                },
            }
            write_manifest(manifest_dir / "work_manifest.json", manifest)

            args = argparse.Namespace(
                demo=False,
                work_id="work_001",
                manifest=None,
                pages=None,
                candidates=None,
                characters=None,
                verified=None,
            )
            with patch.object(server, "ROOT", root):
                config = server.config_from_args(args)

            self.assertEqual(config.pages_path, root / "data_processed" / "manga" / "work_001" / "manga_pages.jsonl")
            self.assertEqual(config.characters_path, root / "characters" / "work_001" / "characters.jsonl")


if __name__ == "__main__":
    unittest.main()

