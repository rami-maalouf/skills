---
name: letterly-process
version: 2.0.0
description: Plan and write local Letterly Magic batches for the Letterly import workflow.
---

# Letterly batch format

Use [the import workflow](../letterly-automation/SKILL.md) for fetching and delivery. The batch folder holds `manifest.json` and one UTF-8 `<rewrite_id>.txt` per new rewrite.

```json
{"notes":[{"note_id":1,"rewrite_id":11,"created":1797000000000,"title":"Walk","tags":["idea"],"chars":27}]}
```

Use the original UTC timestamp in milliseconds, the tag titles in order and the full character count reported by Letterly. Omit `chars` until the full text is available.

- `window` reads both `unprocessed/` and `My Outputs/Transcriptions/` and backs up seven days from the newest recording. Use `--lookback-days N` to change that.
- `import BATCH --plan` reports missing text. `import BATCH` writes complete notes to `unprocessed/`. Empty text or a difference of more than two characters after trimming fails.
- A rewrite ID identifies the same text even if renamed. For matching filenames, keep legacy notes without IDs and skip the same recording. A different recording gets its rewrite ID added to the filename. Untitled notes use the first five words.

To target a particular vault, run `uv run --no-project ai-agents-config/skills/letterly-process/scripts/process.py --vault "$vault"` followed by the command above.
