---
name: obsidian-similar-notes
version: 1.0.0
description: Find notes and sections related to a specific Obsidian note using the local Smart Connections index.
---

# Find related notes

Start from one existing file. For a topic or phrase, [find the original first](../obsidian-search/SKILL.md). Run from life-os with a vault-relative, absolute or working-directory path.

```sh
uv run --no-project ai-agents-config/skills/obsidian-similar-notes/scripts/find_similar.py \
  --vault Obsidian "$note" --mode note --top 10
```

The default `--mode both` also compares headings if section data exists. Use `--mode block` for sections alone. The default `--threshold` is 0.45 for whole notes. Read the original passages before claiming a match.

A missing index is inconclusive. Search the text directly or let Smart Connections index the note in Obsidian. No vault files are changed.
