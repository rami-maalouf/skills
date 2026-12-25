---
name: rami-speak
description: Make audio of Rami speaking in his own cloned voice, locally on his Mac. Finds his real words in his transcripts and notes, drafts with rami-voice, gets his approval, then makes a checked wav or mp3. Use when Rami says "say this in my voice", "use my voice", "use my voice clone", "make a voiceover in my voice", "narrate this as me", "have my AI voice say this", or wants a video narrated by him without recording. Also covers using his voice for narration in OpenMontage videos. For a neutral narrator use read-aloud; to listen in the ElevenReader app use elevenreader.
compatibility: Apple Silicon Mac with uv and ffmpeg. Needs the voice sample in ~/.config/rami-speak, which is never committed.
---

# rami-speak

Two separate jobs: `rami-voice` decides what Rami would say, and this skill turns the approved words into his voice. The voice is LongCat-AudioDiT 3.5B, which Rami picked by ear on 2026-12-25. It is free and nothing is uploaded.

## Pick the path

| Rami gives you | Do |
|---|---|
| The exact words, and asks to hear them | Steps 4 to 6. Do not rewrite them. If something must change (a number to words), tell him. |
| A topic ("say why I started Chalant") | All steps. |
| A video that needs his narration | All steps, then "In an OpenMontage video". |

## Steps

### 1. Find his real words

- **Letterly (best source for how he talks):** `search_notes` with one or two key words, then `get_note` on the best matches. Read the note's transcription. Do not use the Magic rewrite: it smooths out his phrasing. Letterly allows about 5 calls a minute.
- **The vault:** use the `obsidian-search` skill (`~/Documents/life-os/ai-agents-config/skills/obsidian-search/SKILL.md`). `My Outputs/Transcriptions/` holds Magic rewrites, so use it for ideas and stories, not for exact phrasing.
- Some notes are recorded conversations. Take only the words that are clearly his.

Keep the note title next to every line you take, so you can show him where it came from.

### 2. Write the script

- Load `rami-voice` (`~/Documents/life-os/ai-agents-config/skills/rami-voice/SKILL.md`) and follow its rules. Reuse his own sentences where you can, and cut before you rewrite.
- Never invent a memory, number, result or opinion for him. Leave a gap and ask.
- About 155 words make one minute.
- Write for the ear:
  - Numbers, prices, dates and symbols as words: "ninety nine dollars", "twenty twenty six", "percent".
  - Short sentences with normal punctuation. No markdown, arrows, brackets, emojis or links.
  - Spell short forms the way he says them: "because", not "coz"; "for example", not "e.g.".
  - A blank line makes a longer pause.

### 3. Get his approval

Show the exact script and list which lines are his own words and from which note. Point out anything private or about a named person. Wait for his yes. Skip this only when he wrote the script or already approved this exact text.

### 4. Make the audio

Save the approved text to a file, then run:

```bash
uv run --script ~/.agents/skills/rami-speak/scripts/speak.py --file script.txt -o out.wav
```

| Option | Use |
|---|---|
| `--text "..."` | A short line, instead of `--file` |
| `-o out.mp3` | mp3 instead of wav. Use wav for video work |
| `--speed 1.1` | Faster. `0.9` is slower. Stay between 0.8 and 1.25 |
| `--tries 10` | More retries for a stubborn line (default 6) |
| `--overwrite` | Replace an existing file. Without it, the run stops |

A minute of speech takes about three minutes to make, more when lines are retried. Run it in the background for long scripts. The first run on a machine downloads about 6 GB: check the free disk space first. Run one at a time: it needs about 8 GB of memory.

### 5. Read the result

The script transcribes every part again and compares it with the text, because the model can drop a sentence or say a wrong number.

- **Exit code 0:** every part passed. Still read any "heard differently" line: it means a word that is probably only a spelling difference.
- **Exit code 2:** a part failed after every retry. The file exists but is wrong. Do not deliver it. Fix that part and run again.
- **Exit code 1:** nothing was made. Read the message.

`out.wav.json` has the text, start and end in seconds of each part. Parts are one or a few sentences, not single words.

### 6. Let him hear it

Give him the file to play, and say that the check covers the words and not whether it sounds like him. If he does not like it:

| He says | Try |
|---|---|
| Too slow or too fast | `--speed` |
| One line sounds odd | Reword it, or split it into two sentences |
| Flat, or the wrong mood | Shorter sentences and stronger punctuation. The mood comes from the sample, so a different mood needs a new sample |
| Not like me | A new sample (below). Next step up: an ElevenLabs professional clone, see `memory/project_voice_clone.md` in life-os |

## In an OpenMontage video

The tool is `rami_voice_tts`. Follow the pipeline as usual: the script gate there is the approval in step 3. Use his voice only when Rami asked for it. It is never picked automatically.

```python
from tools.tool_registry import registry
registry.discover()
result = registry.get("tts_selector").execute({
    "text": approved_text,
    "preferred_tool": "rami_voice_tts",
    "output_path": "projects/<project-id>/assets/audio/narration-01.wav",
})
```

- Make one sample first and let him hear it before the rest.
- One file per script section keeps retries and edits small.
- `result.data["segments"]` has the timings. For word-synced captions, run the `transcriber` tool on the finished wav.
- If it fails, `result.error` says which words were wrong. Stop and tell him. Never switch to another voice without asking.
- Log it in the decision log: `voice_selection`, provider `rami_voice`, cost 0.

## When it breaks

| Message or sign | Fix |
|---|---|
| `reference.wav` or `reference.txt` not found | The private sample is missing on this machine. The MacBook and the Mac mini both have it. Copy it from the other one over ssh (`scp -r -p`), never through git or an upload |
| A number is heard differently | Write it as words |
| "Chalant" is heard differently | Run again with `--tries 10`, or put it in a longer sentence |
| A very short last line keeps failing | Join it to the sentence before it |
| No space left on device | Ask Rami what to delete. Never delete his files yourself |

## Change the voice sample

The clone copies everything in the sample: mood, pace and room noise.

1. Use 10 to 17 seconds of only Rami, in the mood you want, from a raw microphone track. No music, no other voice, no false starts.
2. Put it in a new folder first. Write the exact words said in `reference.txt`, including repeats.
3. Make the same three lines with the old and the new sample, and let Rami choose.
4. Keep the old pair as a backup before you replace the files in `~/.config/rami-speak/`.

## Limits

- Only Rami's voice, and only for Rami. Never add another person's sample.
- Never publish or send the audio unless he asks for that specific piece. When people could take it for a real recording, tell them it is AI-generated, and turn on the platform's AI label.
- Never use it to pass a voice check, or in a live call.
- This skills repo is public. Never copy the sample or audio made with it into the repo, and never upload the sample.
- English only so far.
