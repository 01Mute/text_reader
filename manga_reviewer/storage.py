from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


JsonObject = dict[str, Any]


@dataclass(frozen=True)
class ReviewConfig:
    root: Path
    pages_path: Path
    candidates_path: Path
    characters_path: Path | None
    verified_path: Path

    @classmethod
    def from_paths(
        cls,
        root: str | Path,
        pages_path: str | Path,
        candidates_path: str | Path,
        characters_path: str | Path | None,
        verified_path: str | Path,
    ) -> "ReviewConfig":
        root_path = Path(root).resolve()
        return cls(
            root=root_path,
            pages_path=resolve_under_root(root_path, pages_path),
            candidates_path=resolve_under_root(root_path, candidates_path),
            characters_path=resolve_under_root(root_path, characters_path) if characters_path else None,
            verified_path=resolve_under_root(root_path, verified_path),
        )


def resolve_under_root(root: Path, candidate: str | Path | None) -> Path:
    if candidate is None:
        raise ValueError("path is required")

    path = Path(candidate)
    if not path.is_absolute():
        path = root / path

    resolved = path.resolve()
    root_resolved = root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise PermissionError(f"path is outside the workspace: {candidate}") from exc
    return resolved


def read_jsonl(path: Path) -> list[JsonObject]:
    if not path.exists():
        return []

    rows: list[JsonObject] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number} is not valid JSONL") from exc
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number} must contain a JSON object")
            rows.append(value)
    return rows


def write_jsonl_atomic(path: Path, rows: list[JsonObject]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=False))
                handle.write("\n")
        Path(temp_name).replace(path)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        raise


def read_json_or_jsonl(path: Path | None) -> list[JsonObject]:
    if path is None or not path.exists():
        return []

    if path.suffix.lower() == ".jsonl":
        return read_jsonl(path)

    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)

    if isinstance(value, list):
        rows = value
    elif isinstance(value, dict) and isinstance(value.get("characters"), list):
        rows = value["characters"]
    else:
        raise ValueError(f"{path} must be a JSON array or contain a characters array")

    if not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"{path} must contain JSON objects")
    return rows


def dialogue_key(row: JsonObject, index: int) -> str:
    for field in ("dialogue_id", "bubble_id", "id"):
        value = row.get(field)
        if value:
            return str(value)
    return f"dlg_{index + 1:06d}"


def normalized_dialogues(rows: list[JsonObject]) -> list[JsonObject]:
    normalized: list[JsonObject] = []
    for index, row in enumerate(rows):
        copy = dict(row)
        copy["dialogue_id"] = dialogue_key(copy, index)
        copy.setdefault("text_type", "unknown")
        copy.setdefault("review_status", "needs_review")
        copy.setdefault("speaker_verified", None)
        normalized.append(copy)
    return sort_dialogues(normalized)


def sort_dialogues(rows: list[JsonObject]) -> list[JsonObject]:
    def sort_key(row: JsonObject) -> tuple[Any, ...]:
        return (
            row.get("reading_order") if row.get("reading_order") is not None else 10**9,
            _natural(row.get("page_id")),
            _natural(row.get("panel_id")),
            _natural(row.get("bubble_id")),
            _natural(row.get("dialogue_id")),
        )

    return sorted(rows, key=sort_key)


def _natural(value: Any) -> str:
    return "" if value is None else str(value)


class MangaReviewStore:
    def __init__(self, config: ReviewConfig):
        self.config = config

    def load_project(self) -> JsonObject:
        pages = read_jsonl(self.config.pages_path)
        characters = read_json_or_jsonl(self.config.characters_path)
        candidates = normalized_dialogues(read_jsonl(self.config.candidates_path))
        verified = normalized_dialogues(read_jsonl(self.config.verified_path))
        verified_by_id = {str(row["dialogue_id"]): row for row in verified}

        dialogues: list[JsonObject] = []
        for candidate in candidates:
            dialogue_id = str(candidate["dialogue_id"])
            merged = dict(candidate)
            if dialogue_id in verified_by_id:
                merged.update(verified_by_id[dialogue_id])
                merged["_has_verified_record"] = True
            else:
                merged["_has_verified_record"] = False
            dialogues.append(merged)

        missing_verified = [
            row for row in verified if str(row["dialogue_id"]) not in {str(item["dialogue_id"]) for item in candidates}
        ]
        dialogues.extend(missing_verified)

        return {
            "pages": pages,
            "characters": characters,
            "dialogues": sort_dialogues(dialogues),
            "paths": {
                "pages": str(self.config.pages_path.relative_to(self.config.root)),
                "candidates": str(self.config.candidates_path.relative_to(self.config.root)),
                "characters": str(self.config.characters_path.relative_to(self.config.root)) if self.config.characters_path else None,
                "verified": str(self.config.verified_path.relative_to(self.config.root)),
            },
        }

    def update_dialogue(self, dialogue_id: str, patch: JsonObject) -> JsonObject:
        project = self.load_project()
        existing = next(
            (row for row in project["dialogues"] if str(row.get("dialogue_id")) == str(dialogue_id)),
            None,
        )
        if existing is None:
            raise KeyError(dialogue_id)

        allowed_fields = {
            "dialogue_text",
            "ocr_text",
            "text_type",
            "speaker_verified",
            "speaker_predicted",
            "review_status",
            "reviewer_note",
            "uncertain_text",
            "translation",
            "confidence",
        }
        updated = dict(existing)
        for key, value in patch.items():
            if key in allowed_fields:
                updated[key] = value

        if updated.get("dialogue_text") is None and updated.get("ocr_text") is not None:
            updated["dialogue_text"] = updated["ocr_text"]
        updated["dialogue_id"] = str(dialogue_id)
        updated["reviewed_at"] = datetime.now(UTC).isoformat()
        updated.pop("_has_verified_record", None)

        verified_rows = normalized_dialogues(read_jsonl(self.config.verified_path))
        by_id = {str(row["dialogue_id"]): row for row in verified_rows}
        by_id[str(dialogue_id)] = updated

        candidate_order = [str(row["dialogue_id"]) for row in normalized_dialogues(read_jsonl(self.config.candidates_path))]
        sorted_rows = sorted(
            by_id.values(),
            key=lambda row: candidate_order.index(str(row["dialogue_id"]))
            if str(row["dialogue_id"]) in candidate_order
            else len(candidate_order),
        )
        write_jsonl_atomic(self.config.verified_path, sorted_rows)
        return updated


def summarize_by_character(project: JsonObject, include_unreviewed: bool = False) -> list[JsonObject]:
    characters = {str(row.get("character_id")): row for row in project.get("characters", []) if row.get("character_id")}
    output: list[JsonObject] = []
    for dialogue in project.get("dialogues", []):
        if dialogue.get("text_type") != "dialogue":
            continue
        if not include_unreviewed and dialogue.get("review_status") != "reviewed":
            continue
        speaker_id = dialogue.get("speaker_verified") or (dialogue.get("speaker_predicted") if include_unreviewed else None)
        if not speaker_id:
            continue
        character = characters.get(str(speaker_id), {})
        output.append(
            {
                "character_id": speaker_id,
                "character_name": character.get("display_name") or speaker_id,
                "dialogue_id": dialogue.get("dialogue_id"),
                "page_id": dialogue.get("page_id"),
                "panel_id": dialogue.get("panel_id"),
                "bubble_id": dialogue.get("bubble_id"),
                "reading_order": dialogue.get("reading_order"),
                "dialogue_text": dialogue.get("dialogue_text") or dialogue.get("ocr_text") or "",
                "review_status": dialogue.get("review_status"),
            }
        )
    return output

