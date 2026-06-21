from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from .common import (
    ExtractedPage,
    clear_existing_pages,
    copy_image_page,
    is_image_name,
    natural_key,
    resolve_zip_href,
    write_image_bytes,
)
from ..storage import JsonObject


class PageExtractionError(RuntimeError):
    pass


def extract_pages(
    *,
    root: Path,
    manifest: JsonObject,
    pdftoppm: str | Path | None = None,
    dpi: int = 200,
    force: bool = False,
) -> list[JsonObject]:
    source_path = root / manifest["source"]["path"]
    processed_dir = root / manifest["paths"]["processed_dir"]
    pages_dir = processed_dir / "pages"
    pages_path = root / manifest["paths"]["pages"]

    if pages_path.exists() and not force:
        raise FileExistsError(f"pages file already exists: {pages_path}")
    if pages_dir.exists() and any(pages_dir.iterdir()) and not force:
        raise FileExistsError(f"pages directory is not empty: {pages_dir}")
    if force:
        clear_existing_pages(pages_dir)

    source_kind = manifest["source"].get("kind")
    if source_kind == "image_folder":
        extracted = extract_image_folder(source_path, pages_dir)
    elif source_kind == "image_file":
        extracted = extract_image_file(source_path, pages_dir)
    elif source_kind == "archive":
        extracted = extract_archive(source_path, pages_dir)
    elif source_kind == "epub":
        extracted = extract_epub(source_path, pages_dir)
    elif source_kind == "pdf":
        extracted = extract_pdf(source_path, pages_dir, pdftoppm=pdftoppm, dpi=dpi)
    else:
        raise PageExtractionError(f"unsupported source kind: {source_kind}")

    if not extracted:
        raise PageExtractionError(f"no pages were extracted from {source_path}")

    rows = []
    for index, page in enumerate(extracted, start=1):
        rows.append(
            {
                "page_id": f"manga_page_{index:06d}",
                "work_id": manifest["work_id"],
                "volume": manifest.get("volume"),
                "chapter": manifest.get("chapter"),
                "page_number": index,
                "image_path": page.image_path.resolve().relative_to(root.resolve()).as_posix(),
                "source_name": page.source_name,
                "width": page.width,
                "height": page.height,
                "reading_direction": manifest.get("reading_direction", "right_to_left"),
                "rights_status": manifest.get("rights_status", "unknown"),
            }
        )
    return rows


def extract_image_folder(source_dir: Path, pages_dir: Path) -> list[ExtractedPage]:
    image_files = sorted(
        [child for child in source_dir.iterdir() if child.is_file() and is_image_name(child.name)],
        key=natural_key,
    )
    return [copy_image_page(source, page_destination(pages_dir, index, source.name)) for index, source in enumerate(image_files, 1)]


def extract_image_file(source_file: Path, pages_dir: Path) -> list[ExtractedPage]:
    return [copy_image_page(source_file, page_destination(pages_dir, 1, source_file.name))]


def extract_archive(source_file: Path, pages_dir: Path) -> list[ExtractedPage]:
    with zipfile.ZipFile(source_file) as archive:
        names = sorted(
            [name for name in archive.namelist() if not name.endswith("/") and is_image_name(name)],
            key=natural_key,
        )
        return [
            write_image_bytes(name, archive.read(name), page_destination(pages_dir, index, name))
            for index, name in enumerate(names, 1)
        ]


def extract_epub(source_file: Path, pages_dir: Path) -> list[ExtractedPage]:
    with zipfile.ZipFile(source_file) as archive:
        ordered_names = epub_image_order(archive)
        if not ordered_names:
            ordered_names = sorted(
                [name for name in archive.namelist() if not name.endswith("/") and is_image_name(name)],
                key=natural_key,
            )
        return [
            write_image_bytes(name, archive.read(name), page_destination(pages_dir, index, name))
            for index, name in enumerate(ordered_names, 1)
        ]


def epub_image_order(archive: zipfile.ZipFile) -> list[str]:
    try:
        container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
        rootfile = next(
            element.attrib["full-path"]
            for element in container.iter()
            if element.tag.endswith("rootfile") and element.attrib.get("full-path")
        )
        opf_root = ElementTree.fromstring(archive.read(rootfile))
    except Exception:
        return []

    opf_dir = Path(rootfile).parent.as_posix()
    manifest_items: dict[str, dict[str, str]] = {}
    spine_ids: list[str] = []
    for element in opf_root.iter():
        tag = element.tag.split("}")[-1]
        if tag == "item" and element.attrib.get("id") and element.attrib.get("href"):
            href = resolve_zip_href(rootfile, element.attrib["href"])
            manifest_items[element.attrib["id"]] = {
                "href": href,
                "media_type": element.attrib.get("media-type", ""),
            }
        elif tag == "itemref" and element.attrib.get("idref"):
            spine_ids.append(element.attrib["idref"])

    image_names: list[str] = []
    seen: set[str] = set()
    for spine_id in spine_ids:
        item = manifest_items.get(spine_id)
        if not item:
            continue
        page_name = item["href"]
        try:
            html = archive.read(page_name).decode("utf-8", errors="ignore")
        except KeyError:
            continue
        for href in re.findall(r"""(?:src|href|xlink:href)\s*=\s*["']([^"']+)["']""", html, flags=re.IGNORECASE):
            image_name = resolve_zip_href(page_name, href)
            if image_name in seen or image_name not in archive.namelist() or not is_image_name(image_name):
                continue
            seen.add(image_name)
            image_names.append(image_name)

    if image_names:
        return image_names

    ordered_manifest_images = [
        item["href"] for item in manifest_items.values() if item["href"] in archive.namelist() and is_image_name(item["href"])
    ]
    return list(dict.fromkeys(ordered_manifest_images))


def extract_pdf(source_file: Path, pages_dir: Path, *, pdftoppm: str | Path | None, dpi: int) -> list[ExtractedPage]:
    pdftoppm_path = resolve_pdftoppm(pdftoppm)
    if pdftoppm_path is None:
        raise PageExtractionError("PDF extraction requires pdftoppm. Pass --pdftoppm or install Poppler.")

    pages_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp_dir:
        prefix = Path(temp_dir) / "page"
        command = [str(pdftoppm_path), "-r", str(dpi), "-png", str(source_file), str(prefix)]
        result = subprocess.run(command, check=False, capture_output=True, text=True)
        if result.returncode != 0:
            error = (result.stderr or result.stdout or "").strip()
            raise PageExtractionError(f"pdftoppm failed: {error}")
        rendered = sorted(Path(temp_dir).glob("page-*.png"), key=natural_key)
        return [
            copy_image_page(source, page_destination(pages_dir, index, source.name))
            for index, source in enumerate(rendered, 1)
        ]


def resolve_pdftoppm(explicit_path: str | Path | None) -> Path | str | None:
    if explicit_path:
        path = Path(explicit_path)
        if not path.exists():
            raise FileNotFoundError(f"pdftoppm not found: {path}")
        return path
    return shutil.which("pdftoppm")


def page_destination(pages_dir: Path, index: int, source_name: str) -> Path:
    suffix = Path(source_name).suffix.lower()
    if not suffix:
        suffix = ".png"
    return pages_dir / f"page_{index:06d}{suffix}"

