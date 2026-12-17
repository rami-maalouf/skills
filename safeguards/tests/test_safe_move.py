"""tests for safe-move. run: uv run --with pytest pytest safeguards/tests"""

import argparse
import errno
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import safe_move  # noqa: E402


@pytest.fixture(autouse=True)
def manifests(tmp_path, monkeypatch):
    folder = tmp_path / "manifests"
    monkeypatch.setenv("SAFE_MOVE_MANIFEST_DIR", str(folder))
    monkeypatch.setattr(safe_move, "MANIFEST_DIR", folder)
    return folder


def tool(*args):
    return subprocess.run([sys.executable, str(ROOT / "safe_move.py"), *map(str, args)], capture_output=True, text=True)


def package(folder: Path, text: str) -> Path:
    folder.mkdir(parents=True)
    (folder / "x.txt").write_text(text)
    return folder


def test_two_packages_with_equal_file_names_keep_their_own_folders(tmp_path):
    # the 2026-12-17 loss: four packages with equal file names went into one folder
    a = package(tmp_path / "a.screenstudio", "content of project A")
    b = package(tmp_path / "b.screenstudio", "content of project B")
    dest = tmp_path / "dest"
    dest.mkdir()

    result = tool(a, b, "--into", dest)

    assert result.returncode == 0, result.stderr
    assert (dest / "a.screenstudio/x.txt").read_text() == "content of project A"
    assert (dest / "b.screenstudio/x.txt").read_text() == "content of project B"
    assert not a.exists() and not b.exists()


def test_second_source_aimed_at_a_used_destination_is_refused(tmp_path):
    a = package(tmp_path / "a", "content of project A")
    b = package(tmp_path / "b", "content of project B")
    dest = tmp_path / "dest"
    dest.mkdir()

    assert tool(a, "--to", dest / "project").returncode == 0
    result = tool(b, "--to", dest / "project")

    assert result.returncode == 2
    assert "REFUSED" in result.stderr
    assert (dest / "project/x.txt").read_text() == "content of project A"
    assert (b / "x.txt").read_text() == "content of project B"


def test_sources_with_one_name_are_refused_before_anything_moves(tmp_path):
    first = package(tmp_path / "one/clip", "first")
    second = package(tmp_path / "two/clip", "second")
    dest = tmp_path / "dest"
    dest.mkdir()

    result = tool(first, second, "--into", dest)

    assert result.returncode == 2
    assert first.exists() and second.exists()
    assert list(dest.iterdir()) == []


def test_names_that_differ_only_by_case_are_refused(tmp_path):
    first = package(tmp_path / "one/Clip", "first")
    second = package(tmp_path / "two/clip", "second")
    dest = tmp_path / "dest"
    dest.mkdir()

    assert tool(first, second, "--into", dest).returncode == 2
    assert list(dest.iterdir()) == []


def test_one_existing_destination_stops_the_whole_batch(tmp_path):
    a = package(tmp_path / "a", "new a")
    b = package(tmp_path / "b", "new b")
    dest = tmp_path / "dest"
    package(dest / "b", "old b")

    result = tool(a, b, "--into", dest)

    assert result.returncode == 2
    assert a.exists() and b.exists()
    assert (dest / "b/x.txt").read_text() == "old b"
    assert not (dest / "a").exists()


def test_missing_destination_folder_is_refused(tmp_path):
    a = package(tmp_path / "a", "a")

    assert tool(a, "--into", tmp_path / "nowhere").returncode == 2
    assert a.exists()


def test_destination_inside_the_source_is_refused(tmp_path):
    a = package(tmp_path / "a", "a")
    (a / "inner").mkdir()

    assert tool(a, "--into", a / "inner").returncode == 2
    assert (a / "x.txt").exists()


def test_dry_run_touches_nothing(tmp_path, manifests):
    a = package(tmp_path / "a", "a")
    dest = tmp_path / "dest"
    dest.mkdir()

    result = tool(a, "--into", dest, "--dry-run")

    assert result.returncode == 0
    assert "nothing was touched" in result.stdout
    assert a.exists() and list(dest.iterdir()) == []
    assert not manifests.exists()


def test_manifest_records_every_file(tmp_path, manifests):
    a = package(tmp_path / "a", "hello")
    dest = tmp_path / "dest"
    dest.mkdir()

    assert tool(a, "--into", dest, "--hash").returncode == 0

    record = json.loads(next(manifests.iterdir()).read_text())
    move = record["moves"][0]
    assert move["state"] == "done"
    assert move["files"]["x.txt"]["size"] == 5
    assert move["files"]["x.txt"]["sha256"] == safe_move.sha256(dest / "a/x.txt")


def test_rename_refuses_to_replace_a_file(tmp_path):
    src = tmp_path / "src.txt"
    dst = tmp_path / "dst.txt"
    src.write_text("new")
    dst.write_text("old")

    with pytest.raises(OSError) as error:
        safe_move.rename_no_replace(src, dst)

    assert error.value.errno == errno.EEXIST
    assert src.read_text() == "new" and dst.read_text() == "old"


@pytest.fixture
def other_disk(tmp_path):
    """a small disk image, so the copy path runs across two real disks."""
    image = tmp_path / "disk.dmg"
    mount = tmp_path / "other-disk"
    mount.mkdir()
    made = subprocess.run(
        ["/usr/bin/hdiutil", "create", "-size", "20m", "-fs", "APFS", "-volname", "safemove", str(image)],
        capture_output=True,
        text=True,
    )
    if made.returncode != 0:
        pytest.skip(f"no disk image: {made.stderr.strip()}")
    subprocess.run(["/usr/bin/hdiutil", "attach", str(image), "-nobrowse", "-mountpoint", str(mount)], check=True, capture_output=True)
    yield mount
    subprocess.run(["/usr/bin/hdiutil", "detach", str(mount), "-force"], capture_output=True)


def options(sources, into, keep_source=False):
    return argparse.Namespace(sources=[str(s) for s in sources], into=str(into), to=None, dry_run=False, hash=False, keep_source=keep_source)


def test_move_to_another_disk_copies_verifies_then_trashes_the_source(tmp_path, other_disk):
    # the source is on the image, so its trash is on the image and not in the user's trash
    src = package(other_disk / "footage", "frames")
    dest = tmp_path / "dest"
    dest.mkdir()
    assert os.stat(src).st_dev != os.stat(dest).st_dev

    assert safe_move.run(options([src], dest)) == 0

    assert (dest / "footage/x.txt").read_text() == "frames"
    assert not src.exists()
    # the trash folder of a disk can not be listed, so name the file in it directly
    trashed = other_disk / ".Trashes" / str(os.getuid()) / "footage/x.txt"
    assert trashed.read_text() == "frames"
    assert not list(dest.glob(".*partial*"))


def test_copy_that_does_not_match_keeps_the_source(tmp_path, other_disk, monkeypatch):
    src = package(tmp_path / "footage", "frames")
    # a copy tool that damages one file on the way
    bad_copy = tmp_path / "bad-copy"
    bad_copy.write_text('#!/bin/bash\n/usr/bin/ditto "$1" "$2" && printf damaged > "$2/x.txt"\n')
    bad_copy.chmod(0o755)
    monkeypatch.setattr(safe_move, "DITTO", str(bad_copy))

    assert safe_move.run(options([src], other_disk)) == 1

    assert (src / "x.txt").read_text() == "frames"
    assert not (other_disk / "footage").exists()


def test_keep_source_leaves_the_source_after_a_verified_copy(tmp_path, other_disk):
    src = package(tmp_path / "footage", "frames")

    assert safe_move.run(options([src], other_disk, keep_source=True)) == 0

    assert (src / "x.txt").read_text() == "frames"
    assert (other_disk / "footage/x.txt").read_text() == "frames"
