---
name: rami-speak
description: Speak text out loud in Rami's own cloned voice, made locally on his Mac. Finds his real words in his transcripts and notes, drafts with rami-voice, gets his approval, then makes a wav or mp3. Use when Rami says "say this in my voice", "use my voice clone", "make a voiceover in my voice", "narrate this as me", or wants an agent to speak for him. For a neutral narrator use read-aloud; to listen in the ElevenReader app use elevenreader.
compatibility: Apple Silicon Mac with uv and ffmpeg. Needs the voice sample in ~/.config/rami-speak, which is never committed.
---

# rami-speak

The words and the voice are separate jobs. `rami-voice` decides what Rami would say. This skill only makes the sound.

## Steps

1. **Skip to step 4 if Rami gave the exact words.** Do not rewrite them.
2. **Find his real words.** Search Letterly (`search_notes`, then `get_note`) and read the original transcription, not the Magic rewrite, which smooths out how he talks. Use `obsidian-search` for the vault.
3. **Draft with `rami-voice`.** Reuse his sentences where you can. Never invent a memory, number or opinion for him: leave a gap and ask.
4. **Get approval of the exact script** unless he wrote it or already approved it. Point out anything private or about a named person.
5. **Speak it:**

   ```bash
   uv run --script <this skill>/scripts/speak.py --file script.txt -o out.wav
   ```

   `--speed 1.1` is faster. A blank line in the script makes a longer pause. An existing file is kept unless you pass `--overwrite`. The first run downloads about 5 GB.
6. **Read the result.** Each chunk is transcribed again and compared with the script. Exit code 2 means a chunk still failed: reword that sentence and run again, and never deliver it as finished. `out.wav.json` has the start and end time of each chunk, for video edits.
7. **Give him the file to hear.** The check covers words, not whether it sounds like him.

## Writing for this voice

- Write numbers, symbols and short forms the way he says them: "ninety nine dollars", "for example".
- Short sentences work best. Very short last lines need the most retries.
- "Chalant" is sometimes misread. The check catches most cases, but listen for it.

## Limits

- Only Rami's voice, and only for Rami. Never add another person's voice sample.
- Never publish or send the audio unless he asks for that specific piece. Tell people it is AI-generated when they could take it for a live or real recording of him.
- Never use it to pass a voice check, or in a live call.
- `~/.config/rami-speak/reference.wav` and `reference.txt` are his voice sample. This skills repo is public: never copy them into it or upload them.
- English only so far. It is not fast enough for live conversation.
