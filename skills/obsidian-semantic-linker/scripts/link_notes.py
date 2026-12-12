"""append related notes only to requested files without a links section."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.smart_connections import (
    Vector,
    get_vault_root,
    load_note_embeddings,
    note_vectors,
    similar_notes,
)

SIMILARITY_THRESHOLD = 0.45
TOP_K = 5


def process_files(
    embeddings: dict[str, Vector],
    vault_root: str,
    target_dir: str = "unprocessed",
    target_paths: list[str] | None = None,
) -> int:
    root = Path(vault_root).resolve()
    vectors = note_vectors(vault_root, embeddings)
    targets = target_paths or [name for name in vectors if Path(name).is_relative_to(target_dir)]
    updates = 0
    for name in targets:
        if name not in vectors:
            continue
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            continue
        if "## Related Notes" in path.read_text(encoding="utf-8"):
            continue

        # wiki links resolve by note name. never link a note to itself.
        links: list[str] = []
        for _, other in similar_notes(name, vectors, SIMILARITY_THRESHOLD):
            title = Path(other).stem
            if title != path.stem and title not in links:
                links.append(title)
            if len(links) == TOP_K:
                break
        if links:
            with path.open("a", encoding="utf-8") as note:
                note.write("\n\n## Related Notes\n" + "".join(f"- [[{title}]]\n" for title in links))
            print(f"Linked: {name} -> {links}")
            updates += 1
    return updates


if __name__ == "__main__":
    try:
        vault = sys.argv[1] if len(sys.argv) > 1 else get_vault_root()
        count = process_files(load_note_embeddings(vault), vault, target_paths=sys.argv[2:])
        print(f"Finished. Updated {count} file(s).")
    except (OSError, ValueError) as error:
        sys.exit(str(error))
