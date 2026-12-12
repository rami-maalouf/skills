---
name: letterly-automation
version: 2.0.0
description: Import Letterly Magic rewrites into Obsidian. Fetch the full text, generate and validate metadata, link related ideas and deliver to Transcriptions.
compatibility: Requires the Letterly MCP for fetching and Obsidian with Smart Connections for new links.
---

# Import recordings

Keep Rami's words intact. This skill imports processed **Magic** rewrites. The separate Letterly agent handles tasks, daily notes and habits. The scripts run locally. Keep the batch and private text out of commits.

Run from life-os. Use a new private folder for this batch and the same paths throughout.

```sh
flow=ai-agents-config/skills/letterly-automation/scripts/workflow.py
work=$(mktemp -d)
uv run --no-project "$flow" window
```

1. Use `created_after` with Letterly `list_notes` and `page_size=100`. Follow every page. For a backfill use the earlier date. Without the connector, report that fetching is blocked.
2. Write `$work/manifest.json` in the [batch format](../letterly-process/SKILL.md). Keep only processed rewrites whose type contains `Magic`. Use the recording's original `Created` time. Run `uv run --no-project "$flow" import "$work" --plan`. Fetch only the rewrites marked `needs text`.
3. Read each `get_rewrite(note_id, rewrite_id)` through every `Next chunk` offset. Save the text after `Content:` as `$work/<rewrite_id>.txt`. Strip the four-space display indent on the first line. Keep every word, quote and line break. Set `chars` to the reported total. Previews are incomplete.
4. Run `uv run --no-project "$flow" import "$work"`. Re-fetch failed text in full. Use [generate-metadata](../generate-metadata/SKILL.md) on the listed notes. Read each original before generating metadata.
5. Run `uv run --no-project "$flow" finish`. Check the moved files and report what was delivered, skipped, failed or remains in the inbox. Never replace another recording.

Only metadata-ready files can move to `Obsidian/My Outputs/Transcriptions/`. With Obsidian open, the workflow waits up to 90 seconds for new connections. A timeout can leave a delivered note without links. Check the file and use [the linker](../obsidian-semantic-linker/SKILL.md) on that note once indexed.
