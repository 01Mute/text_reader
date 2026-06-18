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
