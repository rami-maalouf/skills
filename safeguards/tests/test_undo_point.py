"""tests for undo-point. the restore test makes one real apfs snapshot."""

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "undo-point"


def run(*args, stdin="", env=None):
    return subprocess.run([str(TOOL), *map(str, args)], input=stdin, capture_output=True, text=True, env=env)


def event(command):
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}})


@pytest.fixture
def no_snapshots(tmp_path):
    """an environment where no snapshot exists and none can be made."""
    fake = tmp_path / "tmutil"
    fake.write_text('#!/bin/bash\n[ "$1" = listlocalsnapshots ] && { echo "Snapshots for disk /:"; exit 0; }\nexit 1\n')
    fake.chmod(0o755)
    return {**os.environ, "UNDO_POINT_TMUTIL": str(fake), "UNDO_POINT_LOG": str(tmp_path / "log")}


@pytest.fixture
def quiet(tmp_path):
    return {**os.environ, "UNDO_POINT_LOG": str(tmp_path / "log")}


def newest_age():
    name = run("list").stdout.split()[-1]
    stamp = name.removeprefix("com.apple.TimeMachine.").removesuffix(".local")
    return time.time() - time.mktime(time.strptime(stamp, "%Y-%m-%d-%H%M%S"))


def test_hook_passes_a_plain_command(quiet):
    result = run("hook", stdin=event("ls -la"), env=quiet)

    assert result.returncode == 0
    assert json.loads(result.stdout) == {}
    assert newest_age() <= 600 + 5


def test_hook_makes_a_fresh_snapshot_before_a_command_that_removes_files(quiet):
    result = run("hook", stdin=event("rm -rf build"), env=quiet)

    assert result.returncode == 0
    assert newest_age() <= 60 + 5


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf build",
        "/bin/mv a b",
        "uv run python -c 'import shutil; shutil.move(a, b)'",
        "find . -name '*.tmp' -delete",
        "rsync -a --delete src/ dst/",
        "git clean -fdx",
    ],
)
def test_hook_blocks_a_destructive_command_when_no_snapshot_can_be_made(no_snapshots, command):
    result = run("hook", stdin=event(command), env=no_snapshots)

    assert result.returncode == 2
    assert "no undo point" in result.stderr


def test_hook_blocks_the_codex_command_form_too(no_snapshots):
    codex = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "shell", "tool_input": {"command": ["bash", "-lc", "rm -rf build"]}})

    assert run("hook", stdin=codex, env=no_snapshots).returncode == 2


def test_hook_warns_but_passes_a_read_only_command_when_no_snapshot_can_be_made(no_snapshots):
    result = run("hook", stdin=event("ls -la"), env=no_snapshots)

    assert result.returncode == 0
    assert "undo-point" in json.loads(result.stdout)["systemMessage"]


@pytest.mark.parametrize(
    "command",
    ["tmutil deletelocalsnapshots /", "sudo tmutil thinlocalsnapshots / 99999999999 4", "diskutil apfs deleteSnapshot disk3s5 -uuid X"],
)
def test_hook_blocks_commands_that_delete_snapshots(quiet, command):
    result = run("hook", stdin=event(command), env=quiet)

    assert result.returncode == 2
    assert "only the user deletes snapshots" in result.stderr


def test_hook_passes_input_that_is_not_json(quiet):
    assert run("hook", stdin="not json", env=quiet).returncode == 0


def test_ensure_fails_loudly_when_no_snapshot_can_be_made(no_snapshots):
    assert run("ensure", env=no_snapshots).returncode == 1


def test_a_replaced_file_comes_back_from_the_snapshot(tmp_path, quiet):
    # the 2026-12-17 loss, in small: two files with one name renamed onto one path
    a = tmp_path / "a/x.txt"
    b = tmp_path / "b/x.txt"
    dest = tmp_path / "dest/x.txt"
    for path, text in ((a, "content of project A"), (b, "content of project B")):
        path.parent.mkdir()
        path.write_text(text)
    dest.parent.mkdir()

    assert run("ensure", 0, env=quiet).returncode == 0
    os.rename(a, dest)
    os.rename(b, dest)
    assert dest.read_text() == "content of project B"  # project A is gone from the live disk

    result = run("restore", a, env=quiet)

    assert result.returncode == 0, result.stderr
    restored = Path(result.stdout.splitlines()[-1])
    assert restored.name.startswith("x.txt.restored-")
    assert restored.read_text() == "content of project A"
    assert not a.exists()  # restore adds a copy; it replaces nothing
