import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from manga_reviewer import ingest
from manga_reviewer.storage import read_jsonl


class IngestTests(unittest.TestCase):
    def test_init_work_creates_manifest_index_and_characters(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_dir = root / "data_raw" / "manga" / "work_001"
            source_dir.mkdir(parents=True)
            (source_dir / "001.png").write_bytes(b"fake")

            with patch.object(ingest, "ROOT", root):
                args = argparse.Namespace(
                    work_id="work_001",
                    title="Demo Work",
                    source=str(source_dir.relative_to(root)),
                    language="ja",
                    reading_direction="right_to_left",
                    rights_status="personal_research_only",
                    allowed_use="private",
                    volume="1",
                    chapter="1",
                    notes="sample",
                    character=["A", "B"],
                    force=False,
                    overwrite_characters=False,
                )
                manifest = ingest.init_work(args)

            self.assertEqual(manifest["work_id"], "work_001")
            self.assertEqual(manifest["source"]["kind"], "image_folder")
            self.assertEqual(manifest["source"]["image_count"], 1)
            self.assertTrue((root / "data_processed" / "manga" / "work_001" / "work_manifest.json").exists())

            works = read_jsonl(root / "data_processed" / "manga" / "works.jsonl")
            self.assertEqual(works[0]["work_id"], "work_001")

            characters = read_jsonl(root / "characters" / "work_001" / "characters.jsonl")
            self.assertEqual([row["display_name"] for row in characters], ["A", "B"])

    def test_init_work_does_not_overwrite_characters_by_default(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "data_raw" / "source.pdf"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"%PDF")

            with patch.object(ingest, "ROOT", root):
                base_args = dict(
                    work_id="work_001",
                    title="Demo Work",
                    source=str(source.relative_to(root)),
                    language="unknown",
                    reading_direction="right_to_left",
                    rights_status="unknown",
                    allowed_use="private",
                    volume=None,
                    chapter=None,
                    notes=None,
                )
                ingest.init_work(
                    argparse.Namespace(
                        **base_args,
                        character=["Original"],
                        force=False,
                        overwrite_characters=False,
                    )
                )
                ingest.init_work(
                    argparse.Namespace(
                        **base_args,
                        character=["Replacement"],
                        force=True,
                        overwrite_characters=False,
                    )
                )

            characters = read_jsonl(root / "characters" / "work_001" / "characters.jsonl")
            self.assertEqual([row["display_name"] for row in characters], ["Original"])

    def test_rejects_source_outside_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "root"
            outside = Path(temp_dir) / "outside.pdf"
            root.mkdir()
            outside.write_bytes(b"%PDF")

            with patch.object(ingest, "ROOT", root):
                args = argparse.Namespace(
                    work_id="work_001",
                    title="Demo Work",
                    source=str(outside),
                    language="unknown",
                    reading_direction="right_to_left",
                    rights_status="unknown",
                    allowed_use="private",
                    volume=None,
                    chapter=None,
                    notes=None,
                    character=[],
                    force=False,
                    overwrite_characters=False,
                )
                with self.assertRaises(PermissionError):
                    ingest.init_work(args)


if __name__ == "__main__":
    unittest.main()

