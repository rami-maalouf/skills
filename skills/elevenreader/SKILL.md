---
name: elevenreader
description: Push any text into Rami's ElevenReader library (elevenreader.io) so he can listen to it in the ElevenReader app - a transcript, a vault note, a draft, pasted text, a markdown/txt/html/pdf/epub/docx file, or a web link. Use whenever Rami says "send this to ElevenReader", "push to eleven reader", "add this to my reader", "I want to listen to this", "put this transcript in ElevenReader", or hands over text and wants to hear it later. Also lists and removes reads in his library.
compatibility: >-
  Needs uv. Uses the private API of the elevenreader.io web app (there is no
  public ElevenReader API), signed in with the login that Zen keeps for
  elevenreader.io. Works on macOS and Linux.
---

# elevenreader

Send text to Rami's ElevenReader library. The script uploads it as a document, waits until ElevenReader has processed it, and prints the result. The new read shows in the app on every device (web, iPhone).

The script is `scripts/elevenreader.py` next to this file. It is a self-contained `uv` script: run it with `uv run <path>`. No install step.

## Push text

Pick the input that matches what Rami gave you:

```bash
S=<this skill folder>/scripts/elevenreader.py

# a file: .md, .txt, a vault note, a transcript
uv run $S push "/path/to/note.md"

# text you have in the chat (write it to stdin, never paste it into the command line)
uv run $S push - --title "Title Rami will see" <<'EOF'
...the text...
EOF

# a web page
uv run $S url "https://example.com/article"

# pdf, epub, docx or html: uploaded as they are
uv run $S push "/path/to/book.epub"
```

What `push` does to markdown and plain text, so it sounds right:

- removes the YAML frontmatter, `%%comments%%`, and the `[[link|alias]]` syntax (the alias or note name stays)
- removes `[mm:ss]` timestamps at the start of lines (`--keep-timestamps` keeps them)
- keeps headings, bold speaker names, and lists, by sending the text as HTML. ElevenReader uses the headings as sections

The title is `--title`, else the first `# heading`, else the file name. For pdf, epub and docx ElevenReader picks the title from the content (a docx gets its first line).

`--dry-run` prints the HTML that would be sent, and sends nothing. Use it when the text is long or unusual, to check what the listener will hear.

## Report

The script prints JSON: `read_id`, `title`, `creation_status`, `word_count`, `char_count`, `language`. Tell Rami the title and the word count, and that it is in his library at https://elevenreader.io/library. If `creation_status` is not `finished`, say so: it is still processing, or it failed.

## Other commands

```bash
uv run $S list --limit 10       # newest reads: date, read_id, title
uv run $S delete <read_id>      # remove one read (ask Rami first, unless you just made it as a test)
uv run $S whoami                # which account the login is for
uv run $S login                 # read the login again from Zen
```

## Login

The script signs in with the Firebase refresh token of the elevenreader.io web app. It saves the token in `~/.config/elevenreader/refresh_token` (mode 600) and gets a new access token on every run. The refresh token lasts for months.

- First run on a Mac with Zen: nothing to do. When there is no saved token, or the saved one stops working, the script reads the login from Zen's site storage for elevenreader.io. Zen does not need to be open.
- If the script says it is not logged in: ask Rami to open https://elevenreader.io in Zen and sign in, then run `login`.
- On a machine without Zen (Linux, a cloud agent): Rami runs this in the browser console on elevenreader.io, and pipes the output into `login --stdin`. Never ask him to paste the token into the chat.

  ```javascript
  JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => k.startsWith('firebase:authUser:')))).stsTokenManager.refreshToken
  ```

`whoami` shows which account is signed in.

## Limits

- The API is private. ElevenLabs can change it without notice. If an upload starts to fail with 4xx errors, look at the network calls of the elevenreader.io web app when it adds a document, and update the script. The calls it uses: `POST /v1/reader/reads/add/v2` (form field `from_document` for a file, `from_url` for a link), `GET /v1/reader/reads`, `GET` and `DELETE /v1/reader/reads/{read_id}`, all on `https://api.elevenlabs.io`.
- The open-source MCP server `MIt9/mcp-elevenreader` uses the same API and has more tools (voices, settings, progress). This skill does not need it.
- Every push makes a new read. Pushing the same text twice makes two reads.
