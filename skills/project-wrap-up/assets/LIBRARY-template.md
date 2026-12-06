# library

reusable assets from finished projects. read the entries before you start a project, and reuse what fits. the `project-wrap-up` skill adds entries when a project is done. one home per asset: the entry points to it. a new project copies an asset into its own folder as a starting point.

## homes

where each kind of asset lives. a new kind gets a line here and in its domain's `AGENTS.md`. a home folder is made when its first asset arrives, not before.

| kind | home |
|------|------|
| a tool or script an agent runs | the skill that uses it, in that skill's own repo |
| how to do a kind of work (steps, checks, lessons) | that skill's `SKILL.md` or `references/`; a method that spans several skills goes in its domain folder |
| the user's preferences and taste | memory, one fact per note, in the folder where that work happens |
| raw source (footage, recordings) | where it was recorded; never moved or deleted without the user's word |
| a finished project's record | its project folder, trimmed to what shipped and its source |

## entries

group the entries by kind (`### <kind>`), one block per asset (`#### <asset name>`):

### <kind>

#### <asset name>
- **where:** `<path>`
- **what:** one line
- **use it when:** the situations it fits
- **skip it when:** the situations it does not fit, and what to use instead
- **needs:** what it depends on (fonts, scripts, other assets), and any limit on reuse (whose face or words, with what consent)
- **from:** <the project it came from>, <date>
- **used in:** <projects that reused it later; not the one it came from>
- **status:** current | superseded by <asset> | retired
