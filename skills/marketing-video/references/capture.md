# Capturing real references

The video's credibility comes from 1:1 surfaces. Measure, don't eyeball.

## Get a Chrome you can drive

Two options:

1. **Headless, signed out** (public pages, brand websites): Remotion ships `chrome-headless-shell`.
   ```bash
   B=$(find node_modules/.remotion -name chrome-headless-shell -type f -perm +111 | head -1)
   "$B" --headless --hide-scrollbars --window-size=1512,9000 --virtual-time-budget=15000 --screenshot=page.png https://example.com
   "$B" --headless --virtual-time-budget=15000 --dump-dom https://example.com > page.html
   ```
2. **Visible, signed in** (GitHub PR pages, dashboards): start the Chrome binary directly with a dedicated profile and a debug port, then ask the user to sign in to *that* window.
   ```bash
   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --remote-debugging-port=9222 \
     --user-data-dir="$HOME/.chrome-cdp" --no-first-run --no-default-browser-check "https://github.com/login"
   ```
   Gotchas from the original session:
   - `open -na "Google Chrome" --args ... <url>` hands the URL to the default browser (it opened Dia). Call the binary directly.
   - In zsh, quote URLs that contain `?`, or the shell treats it as a glob and the command fails.
   - Chrome 136+ refuses remote debugging on the default profile; always pass `--user-data-dir`.
   - Confirm with `curl -s http://127.0.0.1:9222/json/version`, and confirm sign-in by checking for `meta[name=user-login]` (GitHub) or the page title (not a login page).

## Drive it

`scripts/cdp.ts` (run with `bun`):
```bash
bun cdp.ts eval   <urlSubstring> script.js            # run JS in the tab whose URL contains urlSubstring
bun cdp.ts shot   <urlSubstring> script.js out.png    # script returns {clip:{x,y,width,height}} in page coords
bun cdp.ts open   <url> script.js                     # new tab, wait, run JS
```
It sets the viewport to 1280x900 at DPR 2 first, so all measurements are at one width. Use the same width for every surface of the same product.

## Measure

`scripts/measure.js` dumps every element under a root that has its own text, an SVG, a border or a background: tag, text, rect relative to the root, font size/line height/weight, color, background, border, radius, shadow. Set `ROOT` at the top. Save the JSON next to the screenshot in `refs/` and cite both in a comment at the top of the surface component.

Things to also capture:
- Icon SVGs: take `outerHTML` in full (do not truncate the `d` attribute) and save under `public/icons/`.
- Text that wraps: read the real value (`textarea.value`, `innerText`) rather than retyping it.
- State variants: hover/pressed colors from the design tokens (`--button-primary-bgColor-hover`), focus rings (`outline`), list indents, nested list markers.
- Colors: computed styles may be in `display-p3`; screenshots are sRGB-converted. Use the computed value, sample the screenshot only to confirm.
- Width-dependent layout (tab widths, counters, "+N -M" positions): re-measure when the numbers change.

## Brand extraction from a website

- CSS: fetch the page's stylesheet chunks and `grep -oE -- '--brand-[a-z0-9-]*:[^;}]+'` for tokens (colors, radii, fonts).
- Assets: `grep -oE '/assets/[A-Za-z0-9_./-]+'` in the DOM dump; download the images the site itself uses (backgrounds, textures) instead of approximating them.
- Components: find how the site renders panels on its own backgrounds (e.g. `rgba(39,39,39,.5)` + `backdrop-blur-md`, square corners, mono chips) and reuse that for your overlay UI. The user wanted "the UI for that background", not a new design.
- Layout grammar: frame lines, plus markers, section rules, margins, card padding. Scale from the site's design width to 1920 with one factor.

## Showing an action you must not perform

When the video needs a state you cannot or should not create (merging a PR, deleting data), capture the intermediate UI only if opening it is harmless (e.g. the "Confirm squash and merge" form opens without merging; press Cancel after measuring and verify nothing changed), and capture the final state from an existing example where it already happened (an older merged PR). Say this to the user.

## When the real system must run

If the video shows CI output, logs, comments: run the real pipeline and pull its outputs (`eas workflow:logs`, `gh pr view --json`). Strip ANSI to segments with colors. If one detail was not observable, write `UNVERIFIED` next to it.

## When Chrome cannot launch (sandboxed sessions)

In a sandboxed Claude Code session, launching Chrome or `chrome-headless-shell` directly can fail (`MachPortRendezvous ... Permission denied`) or hang, and the browser extension may not be connected. Remotion's own browser still works, because Remotion launches it. `scripts/grab.mjs` uses `openBrowser` from `@remotion/renderer`:

```bash
node grab.mjs https://expo.dev ../refs/pages/home 1440 900 measure.js
```

It saves viewport-height screenshot chunks (`home-00.png`...), because one full-page capture fails on long pages with WebGL, and optionally the JSON that a measure script returns. Run it from the Remotion project folder so the import resolves. `cdp.send` returns `{value}` in Remotion's client.

## Brand design system sources, in order of trust

1. **The brand's published design-system packages.** Download the npm tarball (`npm view <pkg> dist.tarball`) and read the tokens, type scale, radii, shadows and icons from it. For Expo: `@expo/styleguide` (tokens, typography: headings are weight 600), `@expo/styleguide-icons` (the dashboard's own icons, including custom ones like Get build, Build, Submit).
2. **The live site's CSS and markup.** Grep CSS chunks for `--brand-*`-style tokens; read component markup (for example the docs code block and terminal block) for structure, padding and radii.
3. **The brand's own product screenshots on its marketing pages.** Logged-in dashboards are often shown as images, with dark variants (`box-3-dark.webp`). Decode the `_next/image` URLs, download them, and sample colors and measure shapes from them. This is how the Expo Workflows graph and the Simulator session card were rebuilt without a login.
4. **The user's signed-in browser**, only if a CDP window or the extension is available. Ask once; don't block on it.

Write what you captured into `refs/DESIGN.md` (tokens and component anatomy, each with its source) before building scenes. "Follow the proper design system" means these sources, not an approximation.
