---
name: obsidian-search
version: 1.0.0
description: Find Rami's writing and recordings by a phrase, topic or theme. Recover the original notes, related ideas and existing drafts before making new work.
allowed-tools:
  - Read
  - Bash
  - Glob
  - Grep
---

# Find the original

Start with the phrase Rami remembers. Return the most useful passage or draft with its path, date and why it fits. Read the body of each match before attributing words to him. Titles, generated summaries and similarity scores are clues. Keep private material local.

From life-os, search the requested folder. For a voice note, try a distinctive phrase and a shorter variant in both places.

```sh
rg -ilF --no-ignore -g '*.md' -- "$phrase" "Obsidian/My Outputs/Transcriptions" Obsidian/unprocessed
```

Read the best match in full. Follow its links **both ways**. Other notes can point to it even when they are missing from its Related Notes section. Search for its title without the extension, and for the phrase in existing work.

```sh
rg -ilF --no-ignore -g '*.md' -- "$title" "Obsidian/My Outputs/Transcriptions" Obsidian/unprocessed
rg -ilF -g '*.md' -e "$phrase" -e "$title" -e "${title// /%20}" content/ notes-processing/
```

Open the actual draft. For other work, search its project folder. Widen to `Obsidian/` for a vault-wide request or if the source is still missing. Try related terms or [compare an existing note](../obsidian-similar-notes/SKILL.md). A short list of similar notes can miss a direct connection.

Mention any unavailable vaults, offline files or incomplete searches. If the task is to resume work, open the existing result and identify the next action.
