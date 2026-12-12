#!/usr/bin/env python3
"""find notes and sections similar to an existing note."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.smart_connections import (
    Block,
    cosine_similarity,
    get_vault_root,
    load_block_embeddings,
    load_note_embeddings,
    normalize,
    note_vectors,
    similar_notes,
)


def resolve_note_path(name: str, root: Path) -> str:
    path = Path(name).resolve()
    if path.is_file() and path.is_relative_to(root):
        return str(path.relative_to(root))
    return str((root / name).resolve().relative_to(root))


def block_level(target: str, blocks: dict[str, Block], threshold: float) -> dict[str, tuple[float, str, str]]:
    # keep the strongest pair of sections for each candidate note.
    sources = {key: normalize(b["vec"]) for key, b in blocks.items() if b["path"] == target}
    best: dict[str, tuple[float, str, str]] = {}
    for key, block in blocks.items():
        path = block["path"]
        if path == target:
            continue
        vector = normalize(block["vec"])
        for source, vec in sources.items():
            score = cosine_similarity(vec, vector)
            if score >= threshold and (path not in best or score > best[path][0]):
                best[path] = score, source, key
    return best


def heading(key: str) -> str:
    return (key.partition("#")[2][:60] or "(root section)") if "#" in key else "(full note)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="absolute, current-directory or vault-relative note path")
    parser.add_argument("--vault")
    parser.add_argument("--mode", choices=["note", "block", "both"], default="both")
    parser.add_argument("--threshold", type=float, default=0.45)
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top must be positive")

    try:
        vault = args.vault or get_vault_root()
        target = resolve_note_path(args.file, Path(vault).resolve())
        if not (Path(vault) / target).is_file():
            parser.error(f"note not found: {target}")
        print(f"Vault : {vault}\nNote  : {target}\n")
        if args.mode in ("note", "both"):
            print("=== Note-level similarity ===")
            vectors = note_vectors(vault, load_note_embeddings(vault))
            if target not in vectors:
                print(f"  '{target}' is not indexed by Smart Connections yet.")
            else:
                matches = similar_notes(target, vectors, args.threshold)[:args.top]
                if not matches:
                    print("  No similar notes above threshold.")
                for score, path in matches:
                    print(f"  {score:.3f}  {Path(path).stem}\n         {path}")
            print()

        if args.mode in ("block", "both"):
            cutoff = args.threshold * 0.85
            print(f"=== Block-level similarity (threshold {cutoff:.2f}) ===")
            blocks = load_block_embeddings(vault)
            if not any(block["path"] == target for block in blocks.values()):
                print(f"  No blocks indexed for '{target}'.")
                return
            pairs = block_level(target, blocks, cutoff)
            if not pairs:
                print("  No similar blocks above threshold.")
            for path in sorted(pairs, key=lambda p: pairs[p][0], reverse=True)[:args.top]:
                score, source, match = pairs[path]
                print(f"  {score:.3f}  {Path(path).stem}")
                print(f"         your section : {heading(source)}")
                print(f"         their section: {heading(match)}\n         {path}")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
