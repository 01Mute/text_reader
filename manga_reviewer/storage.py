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

    @property
    def character_positions_path(self) -> Path:
        return self.candidates_path.parent / "manga_character_positions.jsonl"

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
        character_positions = read_jsonl(self.config.character_positions_path)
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
            "character_positions": character_positions,
            "dialogues": sort_dialogues(dialogues),
            "paths": {
                "pages": str(self.config.pages_path.relative_to(self.config.root)),
                "candidates": str(self.config.candidates_path.relative_to(self.config.root)),
                "characters": str(self.config.characters_path.relative_to(self.config.root)) if self.config.characters_path else None,
                "character_positions": str(self.config.character_positions_path.relative_to(self.config.root)),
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

    def create_dialogue(self, payload: JsonObject) -> JsonObject:
        project = self.load_project()
        page_id = str(payload.get("page_id") or "")
        if not page_id:
            raise ValueError("page_id is required")
        if page_id not in {str(page.get("page_id")) for page in project["pages"]}:
            raise ValueError(f"unknown page_id: {page_id}")

        bbox = payload.get("bbox")
        if not isinstance(bbox, dict):
            raise ValueError("bbox is required")
        clean_bbox = normalize_bbox(bbox)
        if clean_bbox["w"] <= 0 or clean_bbox["h"] <= 0:
            raise ValueError("bbox width and height must be positive")

        candidates = normalized_dialogues(read_jsonl(self.config.candidates_path))
        next_index = len(candidates) + 1
        next_order = next_reading_order(candidates, page_id)
        row: JsonObject = {
            "dialogue_id": next_dialogue_id(candidates, next_index),
            "page_id": page_id,
            "panel_id": payload.get("panel_id") or "panel_000001",
            "bubble_id": next_bubble_id(candidates, next_index),
            "reading_order": next_order,
            "bbox": clean_bbox,
            "tail_tip": normalize_point(payload["tail_tip"]) if isinstance(payload.get("tail_tip"), dict) else None,
            "ocr_text": str(payload.get("ocr_text") or ""),
            "ocr_confidence": payload.get("ocr_confidence"),
            "text_type": payload.get("text_type") or "dialogue",
            "speaker_predicted": payload.get("speaker_predicted"),
            "speaker_candidates": payload.get("speaker_candidates") or [],
            "speaker_verified": None,
            "review_status": payload.get("review_status") or "needs_review",
            "source": payload.get("source") or "manual_gui",
        }

        candidates.append(row)
        write_jsonl_atomic(self.config.candidates_path, sort_dialogues(candidates))
        return row

    def create_character(self, payload: JsonObject) -> JsonObject:
        if self.config.characters_path is None:
            raise ValueError("characters path is not configured")

        characters = read_json_or_jsonl(self.config.characters_path)
        next_index = len(characters) + 1
        display_name = str(payload.get("display_name") or "").strip() or next_character_display_name(characters, next_index)
        row: JsonObject = {
            "character_id": next_character_id(characters, next_index),
            "display_name": display_name,
            "aliases": payload.get("aliases") if isinstance(payload.get("aliases"), list) else [],
            "profile_status": payload.get("profile_status") or "draft",
        }
        characters.append(row)
        write_jsonl_atomic(self.config.characters_path, characters)
        return row

    def update_character(self, character_id: str, payload: JsonObject) -> JsonObject:
        if self.config.characters_path is None:
            raise ValueError("characters path is not configured")

        characters = read_json_or_jsonl(self.config.characters_path)
        updated: JsonObject | None = None
        for character in characters:
            if str(character.get("character_id")) != str(character_id):
                continue
            display_name = str(payload.get("display_name") or "").strip()
            if display_name:
                character["display_name"] = display_name
            aliases = payload.get("aliases")
            if isinstance(aliases, list):
                character["aliases"] = [str(alias) for alias in aliases if str(alias).strip()]
            updated = character
            break

        if updated is None:
            raise KeyError(character_id)
        write_jsonl_atomic(self.config.characters_path, characters)
        return updated

    def create_character_position(self, payload: JsonObject) -> JsonObject:
        project = self.load_project()
        page_id = str(payload.get("page_id") or "")
        character_id = str(payload.get("character_id") or "")
        if not page_id:
            raise ValueError("page_id is required")
        if not character_id:
            raise ValueError("character_id is required")
        if page_id not in {str(page.get("page_id")) for page in project["pages"]}:
            raise ValueError(f"unknown page_id: {page_id}")
        if character_id not in {str(character.get("character_id")) for character in project["characters"]}:
            raise ValueError(f"unknown character_id: {character_id}")

        point = payload.get("point")
        if not isinstance(point, dict):
            raise ValueError("point is required")
        x = max(0, int(round(float(point.get("x", 0)))))
        y = max(0, int(round(float(point.get("y", 0)))))
        positions = read_jsonl(self.config.character_positions_path)
        next_index = len(positions) + 1
        row: JsonObject = {
            "position_id": next_sequential_id(positions, "position_id", "charpos", next_index),
            "page_id": page_id,
            "character_id": character_id,
            "point": {"x": x, "y": y},
            "source": payload.get("source") or "manual_gui",
            "confidence": payload.get("confidence") or 1.0,
        }
        positions.append(row)
        write_jsonl_atomic(self.config.character_positions_path, positions)
        return row

    def infer_speakers(self, page_id: str | None = None) -> list[JsonObject]:
        candidates = normalized_dialogues(read_jsonl(self.config.candidates_path))
        positions = read_jsonl(self.config.character_positions_path)
        pages = {str(page.get("page_id")): page for page in read_jsonl(self.config.pages_path)}
        positions_by_page: dict[str, list[JsonObject]] = {}
        for position in positions:
            positions_by_page.setdefault(str(position.get("page_id")), []).append(position)

        updated: list[JsonObject] = []
        for row in candidates:
            row_page_id = str(row.get("page_id"))
            if page_id and row_page_id != page_id:
                updated.append(row)
                continue
            if row.get("speaker_verified"):
                updated.append(row)
                continue
            page_positions = positions_by_page.get(row_page_id, [])
            if not page_positions or not isinstance(row.get("bbox"), dict):
                updated.append(row)
                continue
            speaker_candidates = infer_speaker_candidates(row, page_positions, pages.get(row_page_id))
            if speaker_candidates:
                row["speaker_candidates"] = speaker_candidates
                row["speaker_predicted"] = speaker_candidates[0]["character_id"]
                row["speaker_confidence"] = speaker_candidates[0]["confidence"]
            updated.append(row)

        write_jsonl_atomic(self.config.candidates_path, sort_dialogues(updated))
        return updated


def normalize_bbox(bbox: JsonObject) -> JsonObject:
    return {
        "x": max(0, int(round(float(bbox.get("x", 0))))),
        "y": max(0, int(round(float(bbox.get("y", 0))))),
        "w": max(0, int(round(float(bbox.get("w", 0))))),
        "h": max(0, int(round(float(bbox.get("h", 0))))),
    }


def normalize_point(point: JsonObject) -> JsonObject:
    return {
        "x": max(0, int(round(float(point.get("x", 0))))),
        "y": max(0, int(round(float(point.get("y", 0))))),
    }


def next_dialogue_id(rows: list[JsonObject], fallback_index: int) -> str:
    return next_sequential_id(rows, "dialogue_id", "dlg", fallback_index)


def next_bubble_id(rows: list[JsonObject], fallback_index: int) -> str:
    return next_sequential_id(rows, "bubble_id", "bubble", fallback_index)


def next_sequential_id(rows: list[JsonObject], field: str, prefix: str, fallback_index: int) -> str:
    highest = 0
    pattern = f"{prefix}_"
    for row in rows:
        value = str(row.get(field) or "")
        if value.startswith(pattern):
            try:
                highest = max(highest, int(value.removeprefix(pattern)))
            except ValueError:
                continue
    return f"{prefix}_{max(highest + 1, fallback_index):06d}"


def next_reading_order(rows: list[JsonObject], page_id: str) -> int:
    orders = [
        int(row["reading_order"])
        for row in rows
        if str(row.get("page_id")) == page_id and isinstance(row.get("reading_order"), int)
    ]
    return max(orders, default=0) + 1


def next_character_display_name(rows: list[JsonObject], fallback_index: int) -> str:
    highest = 0
    for row in rows:
        name = str(row.get("display_name") or "")
        if name.startswith("캐릭터 "):
            try:
                highest = max(highest, int(name.removeprefix("캐릭터 ").strip()))
            except ValueError:
                continue
        elif name.startswith("캐릭터"):
            try:
                highest = max(highest, int(name.removeprefix("캐릭터").strip()))
            except ValueError:
                continue
    return f"캐릭터 {max(highest + 1, fallback_index)}"


def next_character_id(rows: list[JsonObject], fallback_index: int) -> str:
    highest = 0
    for row in rows:
        value = str(row.get("character_id") or "")
        if value.startswith("character_"):
            try:
                highest = max(highest, int(value.removeprefix("character_")))
            except ValueError:
                continue
    return f"character_{max(highest + 1, fallback_index):03d}"


def infer_speaker_candidates(dialogue: JsonObject, positions: list[JsonObject], page: JsonObject | None) -> list[JsonObject]:
    bbox = normalize_bbox(dialogue["bbox"])
    bubble_center = (bbox["x"] + bbox["w"] / 2, bbox["y"] + bbox["h"] / 2)
    tail_tip = dialogue.get("tail_tip") if isinstance(dialogue.get("tail_tip"), dict) else None
    origin = (
        float(tail_tip.get("x", bubble_center[0])),
        float(tail_tip.get("y", bubble_center[1])),
    ) if tail_tip else bubble_center
    page_width = float((page or {}).get("width") or 1)
    page_height = float((page or {}).get("height") or 1)
    page_diag = max(1.0, (page_width**2 + page_height**2) ** 0.5)

    candidates: list[JsonObject] = []
    for position in positions:
        point = position.get("point")
        if not isinstance(point, dict):
            continue
        character_point = (float(point.get("x", 0)), float(point.get("y", 0)))
        dx = character_point[0] - origin[0]
        dy = character_point[1] - origin[1]
        distance = (dx**2 + dy**2) ** 0.5
        distance_score = max(0.0, 1.0 - distance / (page_diag * 0.45))
        side = vector_side(dx, dy)
        confidence = round(min(0.95, max(0.05, distance_score)), 3)
        candidates.append(
            {
                "character_id": position.get("character_id"),
                "confidence": confidence,
                "evidence": [("tail_tip_to_character" if tail_tip else "nearest_character_position"), f"bubble_to_character_{side}"],
                "character_position_id": position.get("position_id"),
                "distance": round(distance, 1),
                "direction": side,
            }
        )

    candidates.sort(key=lambda item: (-float(item["confidence"]), float(item["distance"])))
    return candidates[:3]


def vector_side(dx: float, dy: float) -> str:
    if abs(dx) > abs(dy):
        return "right" if dx > 0 else "left"
    return "below" if dy > 0 else "above"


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
