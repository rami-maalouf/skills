"""import, validate and deliver letterly notes without replacing earlier recordings."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.smart_connections import get_vault_root, wait_for_sc_indexing

SKILLS = Path(__file__).resolve().parents[2]
PROCESS = SKILLS / "letterly-process/scripts/process.py"
METADATA = SKILLS / "generate-metadata/scripts/generate_metadata.py"
LINK = SKILLS / "obsidian-semantic-linker/scripts/link_notes.py"


def ready_notes(inbox: Path) -> list[Path]:
    notes = sorted(inbox.glob("*.md"))
    if not notes:
        return []
    result = subprocess.run(
        [sys.executable, METADATA, "validate", "--json", *notes], capture_output=True, text=True,
    )
    if result.returncode not in (0, 1) or not result.stdout:
        sys.exit(result.stderr or "metadata validation failed")
    rows = json.loads(result.stdout)["files"]
    ready = []
    for path, row in zip(notes, rows, strict=True):
        if row["path"] != str(path):
            sys.exit("metadata results do not match the inbox")
        if row["valid"]:
            ready.append(path)
        else:
            print(f"Pending metadata: {path.name} ({', '.join(row['errors'])})")
    return ready


def finish(root: Path) -> int:
    inbox = root / "unprocessed"
    dest = root / "My Outputs/Transcriptions"
    ready = ready_notes(inbox)
    if not ready:
        print("No notes ready for delivery.")
        return 0

    dest.mkdir(parents=True, exist_ok=True)
    pending = []
    for path in ready:
        if (dest / path.name).exists() or path.is_symlink():
            print(f"Kept in inbox: {path.name} (check duplicate name or link)")
        else:
            pending.append(path.relative_to(root).as_posix())

    moved = 0
    if pending:
        wait_for_sc_indexing(str(root), pending)
        subprocess.run([sys.executable, LINK, root, *pending], check=True)

    for name in pending:
        source = root / name
        try:
            # another machine could have delivered a note while indexing.
            data = source.read_bytes()
            with (dest / source.name).open("xb") as output:
                output.write(data)
            if source.read_bytes() != data:
                print(f"Kept both copies: {name} changed during delivery.", file=sys.stderr)
                continue
            source.unlink()
        except OSError as error:
            print(f"Kept in inbox: {name} ({error})", file=sys.stderr)
            continue
        moved += 1
        print(f"Moved metadata-ready note: {source.name}")
    print(f"Moved {moved} of {len(ready)} metadata-ready notes.")
    return int(moved != len(ready))


def main(args: list[str]) -> int:
    if not args or args[0] in ("--help", "-h"):
        print("usage: workflow.py window [--lookback-days N] | import BATCH [--plan] | finish")
        return int(not args)
    vault = Path(get_vault_root())
    if args == ["finish"]:
        return finish(vault)
    result = subprocess.run([sys.executable, PROCESS, "--vault", vault, *args])
    if args[0] == "import" and "--plan" not in args:
        ready_notes(vault / "unprocessed")
    return result.returncode


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"letterly: {error}")
