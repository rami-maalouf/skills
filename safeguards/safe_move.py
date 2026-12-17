#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""safe-move: move files and folders without ever replacing or merging anything.

    safe-move SOURCE... --into FOLDER    each source keeps its own name inside FOLDER
    safe-move SOURCE --to PATH           the source becomes exactly PATH

rules it enforces:
  - a destination that exists stops the run before anything is touched
  - two sources can not share one destination
  - on the same disk, the move is one rename that the kernel refuses if the
    destination exists (renamex_np with RENAME_EXCL)
  - across disks, it copies, compares every file by size and sha256, and only
    then moves the source to the trash. it never deletes with rm
  - after each move it reads the destination back and compares it with the
    list of files it made before the move
  - every run writes a manifest to ~/Library/Logs/safe-move/

exit codes: 0 done, 2 refused before anything was touched, 1 stopped part way.
"""

import argparse
import ctypes
import errno
import hashlib
import json
import os
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

RENAME_EXCL = 0x4
MANIFEST_DIR = Path(os.environ.get("SAFE_MOVE_MANIFEST_DIR", Path.home() / "Library/Logs/safe-move"))
TRASH = "/usr/bin/trash"
DITTO = "/usr/bin/ditto"


class Refused(Exception):
    """the plan is not safe. nothing was touched."""


class Failed(Exception):
    """a move stopped part way. the message says what state things are in."""


def rename_no_replace(src: Path, dst: Path) -> None:
    """rename src to dst. the kernel refuses when dst exists, so nothing can be replaced."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renamex_np(os.fsencode(src), os.fsencode(dst), RENAME_EXCL) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(dst))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def list_tree(root: Path, hashes: bool) -> dict[str, dict]:
    """every entry under root (or root itself), keyed by relative path. links are not followed."""

    def entry(path: Path) -> dict:
        if path.is_symlink():
            return {"type": "link", "target": os.readlink(path)}
        if path.is_dir():
            return {"type": "dir"}
        info = {"type": "file", "size": path.stat().st_size}
        if hashes:
            info["sha256"] = sha256(path)
        return info

    entries = {".": entry(root)}
    if root.is_dir() and not root.is_symlink():
        for folder, dirnames, filenames in os.walk(root):
            for name in dirnames + filenames:
                path = Path(folder) / name
                entries[str(path.relative_to(root))] = entry(path)
    return entries


def differences(expected: dict[str, dict], actual: dict[str, dict]) -> list[str]:
    problems = []
    for rel in sorted(expected.keys() - actual.keys()):
        problems.append(f"missing: {rel}")
    for rel in sorted(actual.keys() - expected.keys()):
        problems.append(f"extra: {rel}")
    for rel in sorted(expected.keys() & actual.keys()):
        if expected[rel] != actual[rel]:
            problems.append(f"differs: {rel}")
    return problems


def totals(entries: dict[str, dict]) -> tuple[int, int]:
    files = [e for e in entries.values() if e["type"] == "file"]
    return len(files), sum(e["size"] for e in files)


def same_name_key(path: Path) -> str:
    # the default mac file system treats names that differ only by case or unicode form as one
    return unicodedata.normalize("NFC", str(path)).casefold()


def make_plan(sources: list[str], into: str | None, to: str | None) -> list[tuple[Path, Path]]:
    """pair each source with its destination and prove the plan can not replace or merge anything."""
    if to is not None and len(sources) != 1:
        raise Refused("--to takes one source. use --into FOLDER for several sources")

    plan = []
    for raw in sources:
        src = Path(os.path.abspath(raw))
        if not os.path.lexists(src):
            raise Refused(f"source does not exist: {src}")
        if into is not None:
            folder = Path(os.path.abspath(into))
            if not folder.is_dir():
                raise Refused(f"destination folder does not exist: {folder} (make it first: mkdir)")
            dst = folder / src.name
        else:
            dst = Path(os.path.abspath(to))
            if not dst.parent.is_dir():
                raise Refused(f"parent folder does not exist: {dst.parent} (make it first: mkdir)")
        plan.append((src, dst))

    seen: dict[str, Path] = {}
    for src, dst in plan:
        if os.path.lexists(dst):
            raise Refused(f"destination exists already: {dst}")
        key = same_name_key(dst)
        if key in seen:
            raise Refused(f"two sources would land on one destination: {seen[key]} and {src} -> {dst}")
        seen[key] = src
        if dst == src or src in dst.parents:
            raise Refused(f"destination is inside the source: {src} -> {dst}")
    return plan


def move_on_same_disk(src: Path, dst: Path, before: dict[str, dict], hashes: bool) -> None:
    try:
        rename_no_replace(src, dst)
    except OSError as error:
        if error.errno == errno.EEXIST:
            raise Failed(f"destination appeared during the run, nothing moved: {dst}") from error
        raise Failed(f"rename failed, nothing moved: {src} -> {dst}: {error}") from error
    problems = differences(before, list_tree(dst, hashes=hashes))
    if os.path.lexists(src):
        problems.append(f"source still exists: {src}")
    if problems:
        raise Failed(f"moved {src} -> {dst} but the check after the move found:\n  " + "\n  ".join(problems[:20]))


def move_across_disks(src: Path, dst: Path, before: dict[str, dict], keep_source: bool) -> None:
    partial = dst.with_name(f".{dst.name}.safe-move-partial-{os.getpid()}")
    if os.path.lexists(partial):
        raise Failed(f"temporary path exists, nothing moved: {partial}")
    copy = subprocess.run([DITTO, str(src), str(partial)], capture_output=True, text=True)
    if copy.returncode != 0:
        raise Failed(f"copy failed, source is untouched: {copy.stderr.strip()}\n  partial copy left at {partial}")
    problems = differences(before, list_tree(partial, hashes=True))
    if problems:
        raise Failed(
            f"the copy does not match the source, source is untouched: {src}\n  "
            + "\n  ".join(problems[:20])
            + f"\n  partial copy left at {partial}"
        )
    try:
        rename_no_replace(partial, dst)
    except OSError as error:
        raise Failed(f"could not name the verified copy {dst}: {error}\n  it is at {partial}; source is untouched") from error
    if keep_source:
        return
    trash = subprocess.run([TRASH, str(src)], capture_output=True, text=True)
    if trash.returncode != 0 or os.path.lexists(src):
        raise Failed(f"verified copy is at {dst}, but the source could not go to the trash: {src}: {trash.stderr.strip()}")


def write_manifest(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False))


def human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def run(args: argparse.Namespace) -> int:
    plan = make_plan(args.sources, args.into, args.to)

    moves = []
    for src, dst in plan:
        same_disk = os.lstat(src).st_dev == os.stat(dst.parent).st_dev
        if same_disk and args.keep_source:
            raise Refused(f"--keep-source is for a move to another disk; {src} and {dst.parent} are on one disk")
        moves.append({"source": src, "destination": dst, "same_disk": same_disk})

    for move in moves:
        how = "rename" if move["same_disk"] else ("copy, verify" if args.keep_source else "copy, verify, source to trash")
        print(f"{move['source']}\n  -> {move['destination']}  ({how})")
    if args.dry_run:
        print("dry run: nothing was touched")
        return 0

    manifest_path = MANIFEST_DIR / f"{time.strftime('%Y-%m-%d-%H%M%S')}-{os.getpid()}.json"
    record = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "moves": []}
    status = 0
    for move in moves:
        src, dst = move["source"], move["destination"]
        # across disks the hashes are the proof of the copy, so they are not optional
        before = list_tree(src, hashes=args.hash or not move["same_disk"])
        entry = {"source": str(src), "destination": str(dst), "same_disk": move["same_disk"], "state": "started", "files": before}
        record["moves"].append(entry)
        write_manifest(manifest_path, record)
        try:
            if move["same_disk"]:
                move_on_same_disk(src, dst, before, args.hash)
            else:
                move_across_disks(src, dst, before, args.keep_source)
        except Failed as error:
            entry["state"] = f"failed: {error}"
            write_manifest(manifest_path, record)
            print(f"safe-move: STOPPED. {error}", file=sys.stderr)
            status = 1
            break
        entry["state"] = "done"
        write_manifest(manifest_path, record)
        count, size = totals(before)
        print(f"moved and checked: {dst}  ({count} files, {human(size)})")

    print(f"manifest: {manifest_path}")
    return status


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="safe-move",
        description="move files and folders without ever replacing or merging anything.",
    )
    parser.add_argument("sources", nargs="+", metavar="SOURCE")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--into", metavar="FOLDER", help="existing folder; each source keeps its own name inside it")
    where.add_argument("--to", metavar="PATH", help="exact new path for one source; it must not exist")
    parser.add_argument("-n", "--dry-run", action="store_true", help="check the plan and print it; touch nothing")
    parser.add_argument("--hash", action="store_true", help="record sha256 of every file for a same-disk move too")
    parser.add_argument("--keep-source", action="store_true", help="across disks: leave the source in place after the verified copy")
    args = parser.parse_args()
    try:
        return run(args)
    except Refused as error:
        print(f"safe-move: REFUSED, nothing was touched. {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
