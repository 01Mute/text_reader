import argparse
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from manga_reviewer import ingest
from manga_reviewer.storage import read_jsonl


def png_bytes(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\rIHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
        + b"\x00\x00\x00\x00"
        + b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def init_args(source: Path, root: Path, work_id: str = "work_001") -> argparse.Namespace:
    return argparse.Namespace(
        work_id=work_id,
        title="Demo Work",
        source=str(source.relative_to(root)),
        language="ja",
        reading_direction="right_to_left",
        rights_status="personal_research_only",
        allowed_use="private",
        volume="1",
        chapter="1",
        notes=None,
        character=[],
        force=False,
        overwrite_characters=False,
    )


def extract_args(work_id: str = "work_001", *, force: bool = False) -> argparse.Namespace:
    return argparse.Namespace(
        work_id=work_id,
        manifest=None,
        force=force,
        dpi=200,
        pdftoppm=None,
    )


class PageExtractionTests(unittest.TestCase):
    def test_extracts_image_folder_in_natural_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_dir = root / "data_raw" / "manga" / "work_001"
            source_dir.mkdir(parents=True)
            (source_dir / "10.png").write_bytes(png_bytes(10, 20))
            (source_dir / "2.png").write_bytes(png_bytes(2, 3))

            with patch.object(ingest, "ROOT", root):
                ingest.init_work(init_args(source_dir, root))
                pages = ingest.extract_work_pages(extract_args())

            self.assertEqual([page["source_name"] for page in pages], ["2.png", "10.png"])
            self.assertEqual(pages[0]["width"], 2)
            self.assertEqual(pages[0]["height"], 3)
            self.assertTrue((root / pages[0]["image_path"]).exists())

            saved_pages = read_jsonl(root / "data_processed" / "manga" / "work_001" / "manga_pages.jsonl")
            self.assertEqual(len(saved_pages), 2)

    def test_extracts_archive_images(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "data_raw" / "manga" / "book.cbz"
            source.parent.mkdir(parents=True)
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("pages/001.png", png_bytes(8, 9))
                archive.writestr("pages/002.png", png_bytes(10, 11))

            with patch.object(ingest, "ROOT", root):
                ingest.init_work(init_args(source, root))
                pages = ingest.extract_work_pages(extract_args())

            self.assertEqual(len(pages), 2)
            self.assertEqual(pages[1]["source_name"], "pages/002.png")
            self.assertEqual(pages[1]["width"], 10)
            self.assertEqual(pages[1]["height"], 11)

    def test_extracts_epub_images_in_spine_html_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "data_raw" / "manga" / "book.epub"
            source.parent.mkdir(parents=True)
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr(
                    "META-INF/container.xml",
                    """<?xml version="1.0"?>
                    <container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
                      <rootfiles>
                        <rootfile full-path="OPS/content.opf"/>
                      </rootfiles>
                    </container>""",
                )
                archive.writestr(
                    "OPS/content.opf",
                    """<?xml version="1.0"?>
                    <package xmlns="http://www.idpf.org/2007/opf">
                      <manifest>
                        <item id="chap1" href="chap1.xhtml" media-type="application/xhtml+xml"/>
                        <item id="img1" href="images/page_001.png" media-type="image/png"/>
                        <item id="img2" href="images/page_002.png" media-type="image/png"/>
                      </manifest>
                      <spine>
                        <itemref idref="chap1"/>
                      </spine>
                    </package>""",
                )
                archive.writestr(
                    "OPS/chap1.xhtml",
                    """<html xmlns="http://www.w3.org/1999/xhtml">
                      <body>
                        <img src="images/page_002.png"/>
                        <img src="images/page_001.png"/>
                      </body>
                    </html>""",
                )
                archive.writestr("OPS/images/page_001.png", png_bytes(1, 2))
                archive.writestr("OPS/images/page_002.png", png_bytes(3, 4))

            with patch.object(ingest, "ROOT", root):
                ingest.init_work(init_args(source, root))
                pages = ingest.extract_work_pages(extract_args())

            self.assertEqual([page["source_name"] for page in pages], ["OPS/images/page_002.png", "OPS/images/page_001.png"])
            self.assertEqual(pages[0]["width"], 3)
            self.assertEqual(pages[0]["height"], 4)

    def test_extract_pages_requires_force_when_pages_exist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source_dir = root / "data_raw" / "manga" / "work_001"
            source_dir.mkdir(parents=True)
            (source_dir / "001.png").write_bytes(png_bytes(1, 1))

            with patch.object(ingest, "ROOT", root):
                ingest.init_work(init_args(source_dir, root))
                ingest.extract_work_pages(extract_args())
                with self.assertRaises(FileExistsError):
                    ingest.extract_work_pages(extract_args())
                pages = ingest.extract_work_pages(extract_args(force=True))

            self.assertEqual(len(pages), 1)


if __name__ == "__main__":
    unittest.main()

