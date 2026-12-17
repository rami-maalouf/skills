# safeguards

Tools that stop a move or delete from destroying files without a way back.
They exist because of the loss on 2026-12-17: a move script put four recordings
into one folder, files with equal names replaced each other, and no snapshot or
backup existed.

## What is here

- `undo-point` - keeps a recent APFS snapshot of the internal disk and copies a
  lost file back out of one. Run it without arguments for the commands.
- `safe_move.py` (installed as `safe-move`) - moves files and folders. It never
  replaces or merges, checks the result, and writes a manifest to
  `~/Library/Logs/safe-move/`.
- `com.rami.undo-point.plist` - launchd job: a snapshot every 15 minutes, and
  removal of snapshots older than 24 hours.
- `tests/` - `uv run --with pytest pytest tests`. The tests repeat the 2026-12-17
  failure and show that the move is refused and that the file comes back from a
  snapshot. They make real snapshots and a small disk image, so run them outside
  a sandbox.

## How the parts work together

1. launchd makes a snapshot every 15 minutes. This covers every app and agent.
2. Agent harnesses call `undo-point hook` before a tool runs. A command that can
   remove or replace files needs a snapshot at most 60 seconds old; every other
   command needs one at most 10 minutes old. The hook makes the snapshot when it
   is missing. If no snapshot can be made, a destructive command is blocked.
   A command that deletes snapshots is always blocked.
3. `safe-move` makes the replace itself impossible.
4. The rules for agents are in `../AGENTS.md`, section "Moving and Deleting Files".

## Install on a new Mac

```bash
ln -s "$PWD/undo-point" ~/.local/bin/undo-point
ln -s "$PWD/safe_move.py" ~/.local/bin/safe-move
cp -n com.rami.undo-point.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.rami.undo-point.plist
```

Then add the hook command `'<this folder>/undo-point' hook` to each harness:

- Claude Code: `~/.claude/settings.json`, `hooks.PreToolUse`, matcher `Bash`, timeout 20 (seconds)
- Codex: `~/.codex/hooks.json`, `hooks.PreToolUse`, matcher `*`, timeout 20 (seconds). Codex asks you to trust a new hook.
- Gemini CLI: `~/.gemini/settings.json`, `hooks.BeforeTool`, timeout 20000 (milliseconds)

The plist and the hook entries hold absolute paths. Change them for another user.

## Limits

- A snapshot covers the internal disk only. It does not cover external disks or
  files that exist only in the cloud.
- macOS can remove snapshots at any time when the disk is nearly full
  (`tmutil`: "local snapshots are considered purgeable").
- While a snapshot holds a deleted file, the disk does not get that space back.
  The space returns when the snapshot is 24 hours old, or when you delete
  snapshots yourself: `tmutil deletelocalsnapshots /`.
- A snapshot is not a backup. A disk failure takes the snapshots with it.

## Restore a lost file

```bash
undo-point versions /absolute/path/to/file-or-folder
undo-point restore /absolute/path/to/file-or-folder
```

`restore` writes a copy next to the original path, named `<name>.restored-<time>`.
It never replaces a file.
