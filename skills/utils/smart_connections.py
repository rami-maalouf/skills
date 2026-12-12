"""read current smart connections rows and any older per-note vectors still on disk."""

from __future__ import annotations

import json
import math
import struct
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TypedDict

DEFAULT_MODEL = "TaylorAI/bge-micro-v2"
ROW = struct.Struct("<384f")
SF_DATALESS = 0x40000000
Vector = list[float]


class Block(TypedDict):
    path: str
    vec: Vector
    lines: list[int] | None


def get_vault_root() -> str:
    home = Path.home()
    for folder in (
        Path.cwd(),
        Path.cwd() / "Obsidian",
        Path(__file__).resolve().parents[3] / "Obsidian",
        home / "Documents/life-os/Obsidian",
        home / "Library/Mobile Documents/iCloud~md~obsidian/Documents/Obsidian",
    ):
        if (folder / ".smart-env").is_dir():
            return str(folder)
    raise FileNotFoundError("cannot locate Obsidian. check the vault link and Smart Connections")


def _entries(path: Path) -> dict[str, Any]:
    # the last value for a key wins, including a null that removes it.
    entries: dict[str, Any] = {}
    with path.open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            try:
                entries.update(json.loads("{" + line.strip().rstrip(",") + "}"))
            except json.JSONDecodeError:
                print(f"skipped unreadable index row {path.name}:{number}", file=sys.stderr)
    return entries


def _legacy(root: Path, prefix: str, model: str) -> Iterator[tuple[str, dict[str, Any], Vector]]:
    folder = root / ".smart-env"
    if not folder.is_dir():
        raise FileNotFoundError(f"Smart Connections data not found at {folder}")
    for file in (folder / "multi").glob("*.ajson"):
        # opening each evicted legacy file would trigger a separate icloud download.
        if getattr(file.stat(), "st_flags", 0) & SF_DATALESS:
            continue
        for key, entry in _entries(file).items():
            if key.startswith(prefix) and isinstance(entry, dict):
                vector = (entry.get("embeddings") or {}).get(model, {}).get("vec")
                if vector:
                    yield key.removeprefix(prefix), entry, vector


def load_note_embeddings(vault_root: str, model: str = DEFAULT_MODEL) -> dict[str, Vector]:
    root = Path(vault_root)
    notes = {entry.get("path") or key: vec for key, entry, vec in _legacy(root, "smart_sources:", model)}
    folder = root / ".smart-env/smart_sources"
    index = folder / "smart_sources.ajson"
    if not index.is_file() or model != DEFAULT_MODEL:
        return notes

    # one binary file can hold thousands of rows. read each file once.
    matrices: dict[str, bytes] = {}
    for key, entry in _entries(index).items():
        if not key.startswith("smart_sources:") or not isinstance(entry, dict):
            continue
        slots = (entry.get("embedding") or {}).get("default") or {}
        for slot in slots.values():
            if not isinstance(slot, dict):
                continue
            name, row = slot.get("file"), slot.get("file_i")
            if not isinstance(name, str) or Path(name).name != name or not isinstance(row, int) or row < 0:
                continue
            if name not in matrices:
                path = folder / name
                matrices[name] = path.read_bytes() if path.is_file() else b""
            data = matrices[name]
            if (row + 1) * ROW.size <= len(data):
                note = entry.get("path") or key.removeprefix("smart_sources:")
                notes[note] = list(ROW.unpack_from(data, row * ROW.size))
                break
    return notes


def load_block_embeddings(vault_root: str, model: str = DEFAULT_MODEL) -> dict[str, Block]:
    root = Path(vault_root)
    blocks: dict[str, Block] = {}
    for key, entry, vec in _legacy(root, "smart_blocks:", model):
        section = entry.get("key") or key
        path = section.partition("#")[0]
        if (root / path).is_file():
            blocks[section] = {"path": path, "vec": vec, "lines": entry.get("lines")}
    return blocks


def normalize(vector: Vector) -> Vector:
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector] if norm else vector


def cosine_similarity(left: Vector, right: Vector) -> float:
    """dot product of unit vectors from the same model."""
    if len(left) != len(right):
        raise ValueError("incompatible embedding dimensions")
    return sum(a * b for a, b in zip(left, right, strict=True))


def note_vectors(vault_root: str, embeddings: dict[str, Vector]) -> dict[str, Vector]:
    root = Path(vault_root)
    return {path: normalize(vec) for path, vec in embeddings.items() if (root / path).is_file()}


def similar_notes(target: str, vectors: dict[str, Vector], threshold: float) -> list[tuple[float, str]]:
    source = vectors[target]
    scores = []
    for path, vector in vectors.items():
        if path != target:
            score = cosine_similarity(source, vector)
            if score >= threshold:
                scores.append((score, path))
    return sorted(scores, reverse=True)


def wait_for_sc_indexing(vault_root: str, note_paths: list[str], timeout: int = 90) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        missing = set(note_paths).difference(load_note_embeddings(vault_root))
        if not missing:
            return True
        print(f"Waiting for Smart Connections to index {len(missing)} note(s)...", flush=True)
        time.sleep(max(0, min(6, deadline - time.monotonic())))
    print("Indexing timed out. Proceeding with available embeddings.")
    return False
