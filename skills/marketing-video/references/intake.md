# Intake interview

Ask before building. A launch video has many taste decisions, and each one found late costs a re-render. Ask with the AskUserQuestion tool (up to 4 questions per call, 2 to 4 options each, your recommendation first and marked "(Recommended)"). Skip any question the conversation already answers, and don't ask what you can find out yourself (brand colors, fonts, the product's UI).

## Round 1: the story (always)
1. **Goal and audience.** What should a viewer do after watching (install, sign up, try a command, read a post)? Who is it for (developers, buyers, existing users)?
2. **The one moment.** What is the single "magic" moment the video must make obvious? Everything else supports it.
3. **Where it runs.** X, LinkedIn, YouTube, a website hero, a keynote? This sets the aspect ratio (16:9, 9:16, 1:1), the length, and whether it must work muted.
4. **Call to action.** The exact URL or command for the end card. Never invent one.

## Round 2: look and feel (always)
1. **Brand sources.** Which brands appear, and their websites or design systems. In a partnership, whose look leads?
2. **Inspiration.** 1 to 3 videos, sites or posts they like, and what they like about each (pace, transitions, type, sound). Ask for links or files.
3. **Tone.** For example: calm and premium, energetic and punchy, technical and precise, playful.
4. **Sound.** Music bed or SFX only? Sound on by default, or designed to work muted?

## Round 3: production (when relevant)
1. **Real data.** Which real run, account, PR or dataset is shown? Is there a test account? Does anything need to happen for real (a CI run, an action) so it can be captured?
2. **Access.** Pages behind sign-in that need a CDP Chrome session (see `capture.md`).
3. **Length and holds.** The target length. Is any text a must-read (give it a longer hold)?
4. **Versions.** A 9:16 or 1:1 cut later? Captions or subtitles? A version without the end card for embeds?

## During the work
- Before each big decision with real alternatives (a transition style, a layout, a color direction), ask with 2 to 3 options. Use the `preview` field for ASCII layouts or code when a picture helps.
- After each render, ask one focused question about the part you changed if you are unsure ("Is the hold on the comment long enough now?"). Don't ask "is it good?".
- When feedback is vague ("feels off"), ask for a timestamp or the moment, or measure it yourself (`onsets.py`, contact sheets) before guessing.
