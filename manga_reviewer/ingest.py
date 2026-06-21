from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .page_extractors import extract_pages
from .page_extractors.common import IMAGE_EXTENSIONS
from .storage import JsonObject, read_jsonl, resolve_under_root, write_jsonl_atomic


ROOT = Path(__file__).resolve().parent.parent

READING_DIRECTIONS = ("right_to_left", "left_to_right", "top_to_bottom", "custom")
LANGUAGES = ("ja", "ko", "en", "mixed", "unknown")
RIGHTS_STATUSES = ("unknown", "personal_research_only", "licensed", "original", "blocked")
ALLOWED_USES = ("private", "internal", "public_noncommercial", "commercial")

DOCUMENT_EXTENSIONS = {".pdf", ".epub"}
ARCHIVE_EXTENSIONS = {".cbz", ".zip"}
SUPPORTED_FILE_EXTENSIONS = IMAGE_EXTENSIONS | DOCUMENT_EXTENSIONS | ARCHIVE_EXTENSIONS


@dataclass(frozen=True)
class WorkLayout:
    work_id: str
    source_path: Path
    processed_dir: Path
    characters_dir: Path
    manifest_path: Path
    works_index_path: Path
    characters_path: Path

    @classmethod
    def build(cls, root: Path, work_id: str, source: str | Path) -> "WorkLayout":
        source_path = resolve_under_root(root, source)
        processed_dir = resolve_under_root(root, Path("data_processed") / "manga" / work_id)
        characters_dir = resolve_under_root(root, Path("characters") / work_id)
        return cls(
            work_id=work_id,
            source_path=source_path,
            processed_dir=processed_dir,
            characters_dir=characters_dir,
            manifest_path=processed_dir / "work_manifest.json",
            works_index_path=resolve_under_root(root, Path("data_processed") / "manga" / "works.jsonl"),
            characters_path=characters_dir / "characters.jsonl",
        )


def validate_work_id(work_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{1,63}", work_id):
        raise ValueError("work_id must be 2-64 characters using letters, numbers, _ or -")
    return work_id


def classify_source(path: Path) -> JsonObject:
    exists = path.exists()
    if not exists:
        raise FileNotFoundError(f"source does not exist: {path}")

    if path.is_dir():
        images = sorted(child for child in path.iterdir() if child.is_file() and child.suffix.lower() in IMAGE_EXTENSIONS)
        if not images:
            raise ValueError(f"source directory has no supported image files: {path}")
        return {
            "kind": "image_folder",
            "extension": None,
            "exists": True,
            "image_count": len(images),
        }

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_FILE_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_FILE_EXTENSIONS))
        raise ValueError(f"unsupported source extension {suffix!r}; supported: {supported}")

    if suffix in DOCUMENT_EXTENSIONS:
        kind = suffix.removeprefix(".")
    elif suffix in ARCHIVE_EXTENSIONS:
        kind = "archive"
    else:
        kind = "image_file"

    return {
        "kind": kind,
        "extension": suffix,
        "exists": True,
        "size_bytes": path.stat().st_size,
    }


def character_rows(names: list[str]) -> list[JsonObject]:
    rows: list[JsonObject] = []
    for index, raw_name in enumerate(names, start=1):
        name = raw_name.strip()
        if not name:
            continue
        rows.append(
            {
                "character_id": f"character_{index:03d}",
                "display_name": name,
                "aliases": [],
                "profile_status": "draft",
            }
        )
    return rows


def build_manifest(
    *,
    root: Path,
    layout: WorkLayout,
    source_info: JsonObject,
    title: str,
    language: str,
    reading_direction: str,
    rights_status: str,
    allowed_use: str,
    volume: str | None = None,
    chapter: str | None = None,
    notes: str | None = None,
    existing_created_at: str | None = None,
) -> JsonObject:
    now = datetime.now(UTC).isoformat()
    return {
        "work_id": layout.work_id,
        "title": title,
        "medium": "manga",
        "language": language,
        "reading_direction": reading_direction,
        "rights_status": rights_status,
        "allowed_use": allowed_use,
        "volume": volume,
        "chapter": chapter,
        "source": {
            **source_info,
            "path": relative_to_root(root, layout.source_path),
        },
        "paths": {
            "processed_dir": relative_to_root(root, layout.processed_dir),
            "pages": relative_to_root(root, layout.processed_dir / "manga_pages.jsonl"),
            "panels": relative_to_root(root, layout.processed_dir / "manga_panels.jsonl"),
            "speech_bubbles": relative_to_root(root, layout.processed_dir / "manga_speech_bubbles.jsonl"),
            "ocr_results": relative_to_root(root, layout.processed_dir / "manga_ocr_results.jsonl"),
            "dialogue_candidates": relative_to_root(root, layout.processed_dir / "manga_dialogue_candidates.jsonl"),
            "dialogues_verified": relative_to_root(root, layout.processed_dir / "manga_dialogues_verified.jsonl"),
            "characters": relative_to_root(root, layout.characters_path),
        },
        "notes": notes or "",
        "created_at": existing_created_at or now,
        "updated_at": now,
    }


def relative_to_root(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def write_manifest(path: Path, manifest: JsonObject) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    import json

    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def upsert_works_index(index_path: Path, manifest: JsonObject, *, force: bool) -> None:
    rows = read_jsonl(index_path)
    existing_index = next(
        (index for index, row in enumerate(rows) if str(row.get("work_id")) == str(manifest["work_id"])),
        None,
    )
    row = {
        "work_id": manifest["work_id"],
        "title": manifest["title"],
        "medium": manifest["medium"],
        "language": manifest["language"],
        "reading_direction": manifest["reading_direction"],
        "rights_status": manifest["rights_status"],
        "allowed_use": manifest["allowed_use"],
        "source_path": manifest["source"]["path"],
        "manifest_path": manifest["paths"]["processed_dir"] + "/work_manifest.json",
        "updated_at": manifest["updated_at"],
    }
    if existing_index is None:
        rows.append(row)
    elif force:
        rows[existing_index] = row
    else:
        raise FileExistsError(f"work_id already exists in works index: {manifest['work_id']}")
    write_jsonl_atomic(index_path, rows)


def init_work(args: argparse.Namespace) -> JsonObject:
    root = ROOT
    work_id = validate_work_id(args.work_id)
    layout = WorkLayout.build(root, work_id, args.source)
    source_info = classify_source(layout.source_path)

    existing_created_at = None
    if layout.manifest_path.exists():
        if not args.force:
            raise FileExistsError(f"manifest already exists: {layout.manifest_path}")
        existing = read_manifest(layout.manifest_path)
        existing_created_at = existing.get("created_at") if isinstance(existing.get("created_at"), str) else None

    layout.processed_dir.mkdir(parents=True, exist_ok=True)
    layout.characters_dir.mkdir(parents=True, exist_ok=True)

    manifest = build_manifest(
        root=root,
        layout=layout,
        source_info=source_info,
        title=args.title,
        language=args.language,
        reading_direction=args.reading_direction,
        rights_status=args.rights_status,
        allowed_use=args.allowed_use,
        volume=args.volume,
        chapter=args.chapter,
        notes=args.notes,
        existing_created_at=existing_created_at,
    )
    write_manifest(layout.manifest_path, manifest)
    upsert_works_index(layout.works_index_path, manifest, force=args.force)
    maybe_write_characters(layout.characters_path, character_rows(args.character), overwrite=args.overwrite_characters)
    return manifest


def extract_work_pages(args: argparse.Namespace) -> list[JsonObject]:
    root = ROOT
    manifest_path = manifest_path_from_args(root, args)
    manifest = read_manifest(manifest_path)
    pages = extract_pages(
        root=root,
        manifest=manifest,
        pdftoppm=args.pdftoppm,
        dpi=args.dpi,
        force=args.force,
    )
    pages_path = resolve_under_root(root, manifest["paths"]["pages"])
    write_jsonl_atomic(pages_path, pages)
    update_manifest_after_page_extraction(manifest_path, manifest, pages)
    return pages


def manifest_path_from_args(root: Path, args: argparse.Namespace) -> Path:
    if args.manifest:
        return resolve_under_root(root, args.manifest)
    work_id = validate_work_id(args.work_id)
    return resolve_under_root(root, Path("data_processed") / "manga" / work_id / "work_manifest.json")


def update_manifest_after_page_extraction(manifest_path: Path, manifest: JsonObject, pages: list[JsonObject]) -> None:
    extracted_at = datetime.now(UTC).isoformat()
    manifest["page_count"] = len(pages)
    manifest["pages_extracted_at"] = extracted_at
    manifest["updated_at"] = extracted_at
    write_manifest(manifest_path, manifest)


def read_manifest(path: Path) -> JsonObject:
    import json

    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"manifest must be a JSON object: {path}")
    return value


def maybe_write_characters(path: Path, rows: list[JsonObject], *, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        return
    write_jsonl_atomic(path, rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare manga source metadata for dialogue extraction.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init-work", help="Create a work manifest and character template.")
    init.add_argument("--work-id", required=True, help="Stable work id, for example work_001.")
    init.add_argument("--title", required=True, help="Work title.")
    init.add_argument("--source", required=True, help="Source EPUB, PDF, image file, archive, or image folder inside the workspace.")
    init.add_argument("--language", default="unknown", choices=LANGUAGES)
    init.add_argument("--reading-direction", default="right_to_left", choices=READING_DIRECTIONS)
    init.add_argument("--rights-status", default="unknown", choices=RIGHTS_STATUSES)
    init.add_argument("--allowed-use", default="private", choices=ALLOWED_USES)
    init.add_argument("--volume", help="Optional volume label.")
    init.add_argument("--chapter", help="Optional chapter label.")
    init.add_argument("--notes", help="Optional operator note.")
    init.add_argument("--character", action="append", default=[], help="Initial character display name. Can be repeated.")
    init.add_argument("--force", action="store_true", help="Update an existing manifest and works index row.")
    init.add_argument(
        "--overwrite-characters",
        action="store_true",
        help="Overwrite characters.jsonl when --character values are supplied.",
    )
    init.set_defaults(func=handle_init_work)

    extract = subparsers.add_parser("extract-pages", help="Normalize source pages into page images and manga_pages.jsonl.")
    source_selector = extract.add_mutually_exclusive_group(required=True)
    source_selector.add_argument("--work-id", help="Existing work id created with init-work.")
    source_selector.add_argument("--manifest", help="Path to an existing work_manifest.json.")
    extract.add_argument("--force", action="store_true", help="Overwrite existing page images and manga_pages.jsonl.")
    extract.add_argument("--dpi", type=int, default=200, help="PDF render DPI when using pdftoppm.")
    extract.add_argument("--pdftoppm", help="Optional path to pdftoppm for PDF sources.")
    extract.set_defaults(func=handle_extract_pages)
    return parser


def handle_init_work(args: argparse.Namespace) -> None:
    manifest = init_work(args)
    print("Created manga work metadata")
    print(f"work_id: {manifest['work_id']}")
    print(f"title: {manifest['title']}")
    print(f"source: {manifest['source']['path']}")
    print(f"manifest: {manifest['paths']['processed_dir']}/work_manifest.json")
    print(f"characters: {manifest['paths']['characters']}")


def handle_extract_pages(args: argparse.Namespace) -> None:
    pages = extract_work_pages(args)
    print("Extracted manga pages")
    print(f"page_count: {len(pages)}")
    if pages:
        print(f"first_page: {pages[0]['image_path']}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except (FileExistsError, FileNotFoundError, PermissionError, RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None


if __name__ == "__main__":
    main()
