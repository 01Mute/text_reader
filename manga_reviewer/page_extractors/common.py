from __future__ import annotations

import posixpath
import re
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".svg"}


@dataclass(frozen=True)
class ExtractedPage:
    source_name: str
    image_path: Path
    width: int | None
    height: int | None


def natural_key(value: str | Path) -> list[Any]:
    text = str(value).replace("\\", "/").lower()
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def is_image_name(name: str) -> bool:
    return Path(clean_href(name)).suffix.lower() in IMAGE_EXTENSIONS


def clean_href(value: str) -> str:
    split = urlsplit(value)
    return unquote(split.path)


def resolve_zip_href(base_name: str, href: str) -> str:
    href = clean_href(href)
    if href.startswith("/"):
        return posixpath.normpath(href.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(base_name), href))


def copy_image_page(source: Path, destination: Path) -> ExtractedPage:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    width, height = image_size(destination)
    return ExtractedPage(source_name=source.name, image_path=destination, width=width, height=height)


def write_image_bytes(source_name: str, data: bytes, destination: Path) -> ExtractedPage:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    width, height = image_size(destination)
    return ExtractedPage(source_name=source_name, image_path=destination, width=width, height=height)


def image_size(path: Path) -> tuple[int | None, int | None]:
    try:
        try:
            from PIL import Image

            with Image.open(path) as image:
                width, height = image.size
                return int(width), int(height)
        except ImportError:
            pass

        suffix = path.suffix.lower()
        data = path.read_bytes()
        if suffix == ".png":
            return png_size(data)
        if suffix in {".jpg", ".jpeg"}:
            return jpeg_size(data)
        if suffix == ".gif":
            return gif_size(data)
        if suffix == ".webp":
            return webp_size(data)
        if suffix == ".svg":
            return svg_size(data)
    except Exception:
        return None, None
    return None, None


def png_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None, None
    return struct.unpack(">II", data[16:24])


def gif_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 10 or data[:3] != b"GIF":
        return None, None
    return struct.unpack("<HH", data[6:10])


def jpeg_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None, None
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        index += 2
        if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
            continue
        if index + 2 > len(data):
            break
        segment_length = struct.unpack(">H", data[index : index + 2])[0]
        if segment_length < 2 or index + segment_length > len(data):
            break
        if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
            height = struct.unpack(">H", data[index + 3 : index + 5])[0]
            width = struct.unpack(">H", data[index + 5 : index + 7])[0]
            return width, height
        index += segment_length
    return None, None


def webp_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None, None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
        return width, height
    if chunk == b"VP8L" and len(data) >= 25:
        bits = int.from_bytes(data[21:25], "little")
        width = (bits & 0x3FFF) + 1
        height = ((bits >> 14) & 0x3FFF) + 1
        return width, height
    return None, None


def svg_size(data: bytes) -> tuple[int | None, int | None]:
    root = ElementTree.fromstring(data.decode("utf-8", errors="ignore"))
    width = parse_svg_length(root.attrib.get("width"))
    height = parse_svg_length(root.attrib.get("height"))
    if width and height:
        return width, height
    view_box = root.attrib.get("viewBox")
    if view_box:
        parts = [float(part) for part in re.split(r"[\s,]+", view_box.strip()) if part]
        if len(parts) == 4:
            return int(round(parts[2])), int(round(parts[3]))
    return None, None


def parse_svg_length(value: str | None) -> int | None:
    if not value:
        return None
    match = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)", value)
    if not match:
        return None
    return int(round(float(match.group(1))))


def clear_existing_pages(pages_dir: Path) -> None:
    if not pages_dir.exists():
        return
    for child in pages_dir.iterdir():
        if child.is_file() and child.name.startswith("page_"):
            child.unlink()

