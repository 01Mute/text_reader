from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .ingest import read_manifest, validate_work_id
from .storage import MangaReviewStore, ReviewConfig, resolve_under_root, summarize_by_character


ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "app" / "manga-reviewer"
DEMO_DIR = ROOT / "examples" / "manga_review_demo"


class ReviewHTTPServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], handler_class: type[BaseHTTPRequestHandler], store: MangaReviewStore):
        super().__init__(server_address, handler_class)
        self.store = store
        self.root = store.config.root


class ReviewHandler(BaseHTTPRequestHandler):
    server: ReviewHTTPServer

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_file(STATIC_DIR / "index.html")
            return
        if parsed.path.startswith("/static/"):
            static_path = STATIC_DIR / parsed.path.removeprefix("/static/")
            self._send_file(static_path)
            return
        if parsed.path == "/api/project":
            self._send_json(self.server.store.load_project())
            return
        if parsed.path == "/api/export/characters":
            query = parse_qs(parsed.query)
            include_unreviewed = query.get("include_unreviewed", ["false"])[0].lower() == "true"
            project = self.server.store.load_project()
            self._send_json({"rows": summarize_by_character(project, include_unreviewed=include_unreviewed)})
            return
        if parsed.path == "/media":
            self._send_media(parsed.query)
            return
        self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/characters":
            try:
                payload = self._read_json_body()
                created = self.server.store.create_character(payload)
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json({"character": created}, status=HTTPStatus.CREATED)
            return
        if parsed.path.startswith("/api/characters/"):
            character_id = unquote(parsed.path.removeprefix("/api/characters/"))
            try:
                payload = self._read_json_body()
                updated = self.server.store.update_character(character_id, payload)
            except KeyError:
                self._send_error(HTTPStatus.NOT_FOUND, "character not found")
                return
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json({"character": updated})
            return
        if parsed.path == "/api/character-positions":
            try:
                payload = self._read_json_body()
                created = self.server.store.create_character_position(payload)
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json({"character_position": created}, status=HTTPStatus.CREATED)
            return
        if parsed.path == "/api/infer-speakers":
            try:
                payload = self._read_json_body()
                page_id = payload.get("page_id")
                updated = self.server.store.infer_speakers(str(page_id) if page_id else None)
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json({"dialogues": updated})
            return
        if parsed.path == "/api/dialogues":
            try:
                payload = self._read_json_body()
                created = self.server.store.create_dialogue(payload)
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json({"dialogue": created}, status=HTTPStatus.CREATED)
            return
        if parsed.path.startswith("/api/dialogues/"):
            dialogue_id = unquote(parsed.path.removeprefix("/api/dialogues/"))
            try:
                payload = self._read_json_body()
                updated = self.server.store.update_dialogue(dialogue_id, payload)
            except KeyError:
                self._send_error(HTTPStatus.NOT_FOUND, "dialogue not found")
                return
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json({"dialogue": updated})
            return
        self._send_error(HTTPStatus.NOT_FOUND, "not found")

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")

    def _read_json_body(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        if not raw:
            return {}
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("request body must be a JSON object")
        return value

    def _send_media(self, query_string: str) -> None:
        query = parse_qs(query_string)
        image_path = query.get("path", [None])[0]
        if not image_path:
            self._send_error(HTTPStatus.BAD_REQUEST, "missing media path")
            return
        try:
            resolved = resolve_under_root(self.server.root, image_path)
        except PermissionError as exc:
            self._send_error(HTTPStatus.FORBIDDEN, str(exc))
            return
        self._send_file(resolved)

    def _send_file(self, path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            self._send_error(HTTPStatus.NOT_FOUND, "file not found")
            return

        if not resolved.exists() or not resolved.is_file():
            self._send_error(HTTPStatus.NOT_FOUND, "file not found")
            return

        if not _is_allowed_file(resolved, self.server.root):
            self._send_error(HTTPStatus.FORBIDDEN, "file is outside allowed paths")
            return

        content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        data = resolved.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, value: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json({"error": message}, status=status)


def _is_allowed_file(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root.resolve())
        return True
    except ValueError:
        return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the local manga dialogue review GUI.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8787, type=int)
    parser.add_argument("--demo", action="store_true", help="Run with the bundled demo data.")
    source_selector = parser.add_mutually_exclusive_group()
    source_selector.add_argument("--work-id", help="Existing work id created with ingest init-work.")
    source_selector.add_argument("--manifest", help="Path to an existing work_manifest.json.")
    parser.add_argument("--pages", help="Path to manga_pages.jsonl.")
    parser.add_argument("--candidates", help="Path to manga_dialogue_candidates.jsonl.")
    parser.add_argument("--characters", help="Path to characters.json or characters.jsonl.")
    parser.add_argument("--verified", help="Path to manga_dialogues_verified.jsonl.")
    return parser


def config_from_args(args: argparse.Namespace) -> ReviewConfig:
    if args.demo:
        return ReviewConfig.from_paths(
            ROOT,
            DEMO_DIR / "manga_pages.jsonl",
            DEMO_DIR / "manga_dialogue_candidates.jsonl",
            DEMO_DIR / "characters.jsonl",
            DEMO_DIR / "manga_dialogues_verified.jsonl",
        )

    if args.work_id or args.manifest:
        manifest_path = manifest_path_from_args(args)
        manifest = read_manifest(manifest_path)
        paths = manifest["paths"]
        return ReviewConfig.from_paths(
            ROOT,
            paths["pages"],
            paths["dialogue_candidates"],
            paths.get("characters"),
            paths["dialogues_verified"],
        )

    if not args.pages or not args.candidates or not args.verified:
        raise SystemExit("--pages, --candidates, and --verified are required unless --demo, --work-id, or --manifest is used")

    return ReviewConfig.from_paths(ROOT, args.pages, args.candidates, args.characters, args.verified)


def manifest_path_from_args(args: argparse.Namespace) -> Path:
    if args.manifest:
        return resolve_under_root(ROOT, args.manifest)
    work_id = validate_work_id(args.work_id)
    return resolve_under_root(ROOT, Path("data_processed") / "manga" / work_id / "work_manifest.json")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    config = config_from_args(args)
    store = MangaReviewStore(config)
    server = ReviewHTTPServer((args.host, args.port), ReviewHandler, store)
    url = f"http://{args.host}:{args.port}"
    print(f"Manga Dialogue Reviewer is running at {url}")
    print(f"Verified output: {config.verified_path}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
