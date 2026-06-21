import tempfile
import unittest
from pathlib import Path

from manga_reviewer.storage import MangaReviewStore, ReviewConfig, read_jsonl, summarize_by_character, write_jsonl_atomic


class StorageTests(unittest.TestCase):
    def test_jsonl_round_trip(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "rows.jsonl"
            rows = [{"a": 1}, {"b": "한글"}]
            write_jsonl_atomic(path, rows)
            self.assertEqual(read_jsonl(path), rows)

    def test_update_dialogue_saves_verified_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pages = root / "pages.jsonl"
            candidates = root / "candidates.jsonl"
            characters = root / "characters.jsonl"
            verified = root / "verified.jsonl"

            write_jsonl_atomic(pages, [{"page_id": "p1", "image_path": "page.svg"}])
            write_jsonl_atomic(candidates, [{"dialogue_id": "d1", "page_id": "p1", "ocr_text": "hello"}])
            write_jsonl_atomic(characters, [{"character_id": "c1", "display_name": "A"}])

            config = ReviewConfig.from_paths(root, pages, candidates, characters, verified)
            store = MangaReviewStore(config)
            updated = store.update_dialogue(
                "d1",
                {
                    "dialogue_text": "hello!",
                    "speaker_verified": "c1",
                    "text_type": "dialogue",
                    "review_status": "reviewed",
                },
            )

            self.assertEqual(updated["speaker_verified"], "c1")
            saved = read_jsonl(verified)
            self.assertEqual(saved[0]["dialogue_text"], "hello!")
            self.assertEqual(saved[0]["review_status"], "reviewed")

    def test_create_dialogue_saves_candidate_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pages = root / "pages.jsonl"
            candidates = root / "candidates.jsonl"
            characters = root / "characters.jsonl"
            verified = root / "verified.jsonl"

            write_jsonl_atomic(pages, [{"page_id": "p1", "image_path": "page.svg"}])
            write_jsonl_atomic(characters, [{"character_id": "c1", "display_name": "A"}])

            config = ReviewConfig.from_paths(root, pages, candidates, characters, verified)
            store = MangaReviewStore(config)
            created = store.create_dialogue(
                {
                    "page_id": "p1",
                    "bbox": {"x": 10.2, "y": 20.8, "w": 100.4, "h": 50.1},
                }
            )

            self.assertEqual(created["dialogue_id"], "dlg_000001")
            self.assertEqual(created["bubble_id"], "bubble_000001")
            self.assertEqual(created["bbox"], {"x": 10, "y": 21, "w": 100, "h": 50})
            self.assertEqual(created["review_status"], "needs_review")

            saved = read_jsonl(candidates)
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["source"], "manual_gui")

    def test_create_and_rename_character(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pages = root / "pages.jsonl"
            candidates = root / "candidates.jsonl"
            characters = root / "characters.jsonl"
            verified = root / "verified.jsonl"

            write_jsonl_atomic(pages, [{"page_id": "p1", "image_path": "page.svg"}])

            config = ReviewConfig.from_paths(root, pages, candidates, characters, verified)
            store = MangaReviewStore(config)
            created = store.create_character({})
            renamed = store.update_character(created["character_id"], {"display_name": "프리렌"})

            self.assertEqual(created["display_name"], "캐릭터 1")
            self.assertEqual(renamed["display_name"], "프리렌")
            saved = read_jsonl(characters)
            self.assertEqual(saved[0]["character_id"], "character_001")
            self.assertEqual(saved[0]["display_name"], "프리렌")

    def test_infer_speakers_uses_character_positions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            pages = root / "pages.jsonl"
            candidates = root / "candidates.jsonl"
            characters = root / "characters.jsonl"
            verified = root / "verified.jsonl"

            write_jsonl_atomic(pages, [{"page_id": "p1", "image_path": "page.svg", "width": 1000, "height": 1000}])
            write_jsonl_atomic(
                candidates,
                [
                    {
                        "dialogue_id": "d1",
                        "page_id": "p1",
                        "bbox": {"x": 100, "y": 100, "w": 120, "h": 100},
                        "ocr_text": "",
                    }
                ],
            )
            write_jsonl_atomic(
                characters,
                [
                    {"character_id": "c1", "display_name": "A"},
                    {"character_id": "c2", "display_name": "B"},
                ],
            )

            config = ReviewConfig.from_paths(root, pages, candidates, characters, verified)
            store = MangaReviewStore(config)
            store.create_character_position({"page_id": "p1", "character_id": "c1", "point": {"x": 200, "y": 250}})
            store.create_character_position({"page_id": "p1", "character_id": "c2", "point": {"x": 900, "y": 900}})
            updated = store.infer_speakers("p1")

            self.assertEqual(updated[0]["speaker_predicted"], "c1")
            self.assertEqual(updated[0]["speaker_candidates"][0]["character_id"], "c1")
            self.assertIn("nearest_character_position", updated[0]["speaker_candidates"][0]["evidence"])

    def test_summarize_by_character_uses_reviewed_dialogues(self):
        project = {
            "characters": [{"character_id": "c1", "display_name": "A"}],
            "dialogues": [
                {
                    "dialogue_id": "d1",
                    "text_type": "dialogue",
                    "review_status": "reviewed",
                    "speaker_verified": "c1",
                    "dialogue_text": "line",
                },
                {
                    "dialogue_id": "d2",
                    "text_type": "dialogue",
                    "review_status": "needs_review",
                    "speaker_verified": "c1",
                    "dialogue_text": "draft",
                },
            ],
        }
        rows = summarize_by_character(project)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["character_name"], "A")
        self.assertEqual(rows[0]["dialogue_text"], "line")


if __name__ == "__main__":
    unittest.main()
