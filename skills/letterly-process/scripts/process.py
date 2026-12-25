"""plan or import full letterly magic rewrites from a local batch."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.smart_connections import get_vault_root

CREATED = re.compile(r"^Created:\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})", re.M)
REWRITE = re.compile(r"^letterly_rewrite_id:\s*(\d+)", re.M)
RECORDING = re.compile(r"^letterly_note_id:\s*(\d+)", re.M)


class Recording(TypedDict):
    note_id: int
    rewrite_id: int
    created: int
    title: str
    tags: list[str]
    chars: int | None


def key(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def scan_vault(root: Path) -> tuple[datetime | None, set[int], dict[str, int | None]]:
    newest = None
    rewrites: set[int] = set()
    # older recordings have no identifiers. keep their filename as a duplicate check.
    files: dict[str, int | None] = {}
    for folder in [root / "unprocessed", root / "My Outputs/Transcriptions"]:
        for path in folder.glob("*.md"):
            header, end, _ = path.read_text(encoding="utf-8").partition("\n---")
            if not end or not header.startswith("---\n"):
                header = ""
            note = RECORDING.search(header)
            files[key(path.name)] = int(note[1]) if note else None
            if match := REWRITE.search(header):
                rewrites.add(int(match[1]))
            if match := CREATED.search(header):
                date = datetime.fromisoformat(match[1])
                if newest is None or date > newest:
                    newest = date
    return newest, rewrites, files


def load_manifest(directory: Path) -> list[Recording]:
    rows = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))["notes"]
    return [
        Recording(
            note_id=int(row["note_id"]), rewrite_id=int(row["rewrite_id"]),
            title=str(row["title"] or "").strip(), created=int(row["created"]),
            tags=[str(tag).strip().removeprefix("#").strip() for tag in row.get("tags") or []],
            chars=int(row["chars"]) if row.get("chars") is not None else None,
        )
        for row in rows
    ]


def filename(title: str) -> str:
    stem = re.sub(r'[/\\*?:"<>|\x00-\x1f]', "", title)
    # leave room for a disambiguating id, even for multibyte titles.
    stem = stem.encode()[:200].decode(errors="ignore").strip(" .")
    return (stem or "Untitled Note") + ".md"


def build_note(item: Recording, text: str) -> str:
    tags = list(dict.fromkeys(t for t in item["tags"] if t))
    tag_lines = "".join(f"\n  - {json.dumps(tag, ensure_ascii=False)}" for tag in tags)
    created = datetime.fromtimestamp(item["created"] / 1000, timezone.utc)
    return f"""---
Status: 🎙️
tags:
  - note
letterly_tags:{tag_lines or ' []'}
letterly_note_id: {item['note_id']}
letterly_rewrite_id: {item['rewrite_id']}
Links:
Created: {created:%Y-%m-%dT%H:%M:%S}
---

{text}
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("window").add_argument("--lookback-days", type=int, default=7)
    batch = sub.add_parser("import")
    batch.add_argument("batch_dir", type=Path)
    batch.add_argument("--plan", action="store_true")
    args = parser.parse_args()

    root = args.vault or Path(get_vault_root())
    if not root.is_dir():
        parser.error(f"vault unavailable: {root}")
    newest, rewrites, files = scan_vault(root)
    if args.command == "window":
        if newest is None:
            sys.exit("no Created dates found in the vault. pass an explicit date to list_notes.")
        since = (newest - timedelta(days=args.lookback_days)).date()
        print(json.dumps({"created_after": since.isoformat(), "newest_note": newest.isoformat()}))
        return 0

    inbox = root / "unprocessed"
    created = skipped = pending = failed = 0
    for item in load_manifest(args.batch_dir):
        rid, nid, title = item["rewrite_id"], item["note_id"], item["title"]
        if rid in rewrites:
            print(f"skipped: {title} (rewrite {rid} already in vault or batch)")
            skipped += 1
            continue
        rewrites.add(rid)
        source = args.batch_dir / f"{rid}.txt"
        text = source.read_text(encoding="utf-8").strip() if source.is_file() else None
        label = title if title and title != "Untitled" else " ".join((text or "").split()[:5])
        name = filename(label)
        if label and key(name) in files:
            if files[key(name)] in (None, nid):
                print(f"skipped: {title} (same recording or legacy file name)")
                skipped += 1
                continue
            name = f"{Path(name).stem} ({rid}).md"

        if text is None:
            print(f"needs text: note {nid} rewrite {rid} - {title}")
            pending += 1
            continue
        if args.plan:
            continue
        expected = item["chars"]
        if not text or expected is None or abs(len(text) - expected) > 2:
            print(f"failed: {title}: text has {len(text)} chars but letterly reports {expected}")
            failed += 1
            continue
        path = inbox / name
        body = build_note(item, text)
        try:
            inbox.mkdir(exist_ok=True)
            if key(name) in files:
                raise FileExistsError(name)
            with path.open("x", encoding="utf-8") as out:
                out.write(body)
        except OSError as error:
            print(f"failed: {title}: {error}")
            failed += 1
            continue
        files[key(name)] = nid
        created += 1
        print(f"created: unprocessed/{name}")

    print(f"summary: created {created}, skipped {skipped}, needs text {pending}, failed {failed}")
    return int(failed > 0 or (pending > 0 and not args.plan))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"cannot import notes: {error}")
