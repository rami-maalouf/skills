# finding a project's files and their readers

## is it finished

the user's word decides. look for these signs before you ask, and quote them in the question:
- a memory note or memory index line that says pending, waiting, next, todo, or "until you pick"
- the last message of a thread that worked on it ends with a question or an open choice
- feedback or a decision that is newer than the project's last commit
- a test, preview or review page that lives only in a temp folder or a running server
- parts with their own schedule: shorts, an a/b test, a print run, a second version

ask one question with the signs you found: "the memory note says the font test is waiting on you. is the project finished as it is, finished with a change, dropped, or still going?"

## where a project's files are

search all of these. a slug search alone misses most of them: recorders and tools name files their own way.

1. **memory notes.** read every memory note about the project first (search the memory folders for the slug and the project's words). they are often the project's diary and name every path: raw recordings, work folders, exports, scripts, temp files, other repos.
2. **the project's own records.** briefs, readmes, decision files, build scripts: every path they name.
3. **the repos.** `git grep -il <slug>`, also with the words of the slug and with the short ids the project used (S1 ... S22). search every repo the memory notes or records name, not only the workspace.
4. **outside the repos.** raw recordings, exports and downloads (`~/Movies`, `~/Downloads`), and the temp folders. match by slug, by the project's words, by short ids, and by date: files changed between the project's first and last day.
5. **the threads.** find the agent threads that worked on it: the `originSessionId` in a memory note's frontmatter, a search of the agent transcripts (`grep -l <slug> ~/.claude/projects/*/*.jsonl`), or the app's thread search. their transcripts name the temp paths they wrote: `grep -oE '/tmp/[^" ]+'`.

a match older than the project's first day is not the project's (an old download with the same word). list it under "not in this plan".

## who reads a file

before a file moves or goes, find everything that reads it:
- run the inventory with `--repo` for every repo the project touched, and `--search` for every folder outside the repos that holds the project's scripts or jobs (a work folder in `~/Movies`). it searches tracked and untracked files, by path (sure) and by a distinctive name (maybe)
- a script that names a package in a variable (`PKG = f"{ROOT}/<project>.screenstudio"`) is a reader even when no search finds the full path: read the project's own scripts
- other repos often read a project's files live: render jobs, end cards, scripts that build from them. a file with a reader in another repo stays where it is until that reader changes
- later projects may have copied the project's values (colors, fonts, a layout): search for the distinctive values, not only the paths. those projects go in the asset's `used in` line

## ownership

- a thread that is done (idle, its project finished) does not block: label its files like your own, name it as the owner, and tell it what changed
- a thread that is still active on the files: its files are **ask**
- a thread that only read the project's memory note (another project looking things up) is not a worker
- forks of one thread are one owner
- when the wrap-up runs in one of the project's own threads, that thread owns its files
- the user decides anything with no clear owner

## dates

"newer than the last commit": in a project across several repos, compare each repo's files with that repo's last commit. a folder's date is its newest file inside: its own date changes when something inside it is deleted.
