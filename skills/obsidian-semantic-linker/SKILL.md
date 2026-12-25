---
name: obsidian-semantic-linker
version: 1.0.0
description: Append a Related Notes section to requested Obsidian notes using the local Smart Connections index.
---

# Link notes

This changes notes. For a read-only lookup use [similar notes](../obsidian-similar-notes/SKILL.md). From life-os, pass each requested vault-relative file by name.

```sh
uv run --no-project ai-agents-config/skills/obsidian-semantic-linker/scripts/link_notes.py Obsidian "$note"
```

Without file arguments, it targets all of `unprocessed/`. It leaves existing Related Notes sections alone. The linker and search use [the same reader and ranking](../utils/smart_connections.py). A missing index entry can mean the note is new. Open Obsidian for indexing before retrying. Verify which files actually changed.
