---
name: project-wrap-up
description: Close out a finished project - sort every file it made into keep, move to the shared library, or delete; put each reusable asset (a layout, a script, a playbook, a font, a palette, a face photo, a method) where its kind lives; add it to the library catalog with when to use it and when to skip it; then delete the rest after one approved plan. Use this whenever the user says a project is done, published, shipped, delivered or over and wants to clean up, tidy, archive, consolidate, free disk space, "delete what we don't need", "keep what's useful for next time", or asks what from a past project can be reused, even if they never say "wrap up". Also use it at the start of a new project to check the catalog for assets to reuse.
---

# project-wrap-up

a finished project leaves three kinds of things behind: what shipped, what the next project can use, and everything else. this skill keeps the first, puts the second where future projects will find it, and deletes the third. the user approves one plan before anything moves or is deleted.

the catalog is `LIBRARY.md` at the workspace root (in life-os: `life-os/LIBRARY.md`). it has two parts:
- **homes:** where each kind of asset lives. the workspace decides this, not the skill. read it first.
- **entries:** one per reusable asset, with where it is, when to use it and when to skip it.

no `LIBRARY.md` yet: create it from `assets/LIBRARY-template.md`, fill in the homes from the workspace's own folders and `AGENTS.md` files, and show the homes to the user before you add entries.

the reference files hold the details. read each when its step comes:
- `references/finding.md`: how to tell if a project is finished, and how to find every file and every reader of it
- `references/sorting.md`: the hard cases (a file that is both shipped and reusable, extracting a part, "keep until", sidecars, other people's data)
- `references/deleting.md`: disk sizes on apfs, the trash, ignored files, open files, checks that do not destroy what they check

## at the start of any project

read the catalog entries. for each one that fits, say which asset you would reuse and why, and ask before you build something it already covers. at wrap-up, add the project to the `used in` line of each asset it reused. that line is how the next agent knows an asset is alive.

## the wrap-up

work in a folder for this wrap-up that is not cleaned by it: in life-os, `tmp/<slug>-wrap-up/`. put the inventory and the plan there.

### 1. is it finished?

look for signs first, then ask (`references/finding.md`, "is it finished"): memory notes that say pending or waiting, a thread whose last message is a question, feedback newer than the last commit, a test that only lives in a temp folder. the user's word decides. four answers lead to four paths:
- **finished:** wrap it up
- **finished, with a change still to make:** make the change and commit it, then wrap up
- **finished, with parts still going** (shorts, an a/b test, a print run): wrap up the rest. what the parts need (their sources, inputs and deliverables) is **keep** or **later**; their clear scratch is a normal delete
- **dropped:** keep the source as the record, write "not shipped", and still write the lessons
- **in progress:** stop

also check whether it was partly wrapped up before: git log for an earlier cleanup, and catalog entries `from` this project.

### 2. find everything it made, and everything that reads it

a project spreads out: repo folders, other repos, raw recordings outside the repo, downloads, temp scratch, memory notes, other threads. follow `references/finding.md`. read the project's memory notes first: they often name every path.

then run the inventory, from the workspace root, with every repo the project touched:

```bash
uv run <skill dir>/scripts/inventory.py <path> ... --repo <repo> --repo <other repo> \
  --search <work folder outside the repos> --scan /tmp --since <first day> \
  --depth 1 --json tmp/<slug>-wrap-up/inventory.json
```

it gives each item its apparent size and, on apfs, its private size (what deleting it alone frees), its git state, a hint when it looks rebuildable, and which files read it (sure hits by path, maybe hits by name). `--search` also finds readers in folders outside the repos (a work folder's scripts that read a project package). `--scan` lists loose files changed since the project began (temp files, downloads). a macos package (`.screenstudio`, `.app`, `.fcpbundle`) and a temp folder each count as one item. use `--depth-for <path> <n>` to go deeper only where a folder mixes kinds.

### 3. sort every item

give each item one label, an owner and a one-line reason:

| label | what | examples |
|-------|------|----------|
| **keep** | what shipped in its delivered format, and the minimum source to rebuild it | the final files, the layouts that render them, the inputs those layouts read |
| **library** | reusable by another project: put it where its kind lives and add a catalog entry | a layout, a script, a method, a palette |
| **lesson** | knowledge, not a file: write it where the next agent doing this work will read it | a rule into a skill, a step into a playbook, a preference into memory |
| **later** | needed now, deletable when something happens | files only the unfinished shorts use: "delete when the last short ships" |
| **delete** | not needed and not reusable | renders that rebuild, unchosen variants once their lessons are written, downloads that can be fetched again, scratch, caches |
| **ask** | a call the agent should not make alone | deleting raw footage that would free real space, a version the user asked for by name, anything the user named, files with no clear owner, files an active thread is still using, a new home for a new kind, a stand-in for a real asset the user has not given |

the bar for **library**: all four must be true.
1. a future project could plausibly use it, as is or as a starting point
2. the reusable part is not tied to this project's content (a layout that takes new text and photos passes; this video's headline does not)
3. it is hard to remake: more than about 15 minutes, or a decision the user made that should not be made again
4. it may be reused: no one's private data, and no one's face, name or words beyond what they agreed to

when an item is both **keep** and **library** (the shipped layout is the best reusable layout), leave it where it is and point the entry at it. other cases: `references/sorting.md`.

another thread's files get normal labels too, with the owner named and the action "tell the thread". **ask** is for judgment calls, not for every file someone else made.

### 4. one plan, one yes

show one table, grouped by label: path, owner, size (the private size on apfs), action, reason. write your labels as rules in `tmp/<slug>-wrap-up/labels.tsv` and let `scripts/plan.py` build the table and the totals from the inventory: it also lists every row no rule covers. then the totals, as three numbers, because "space freed" is easy to get wrong (`references/deleting.md`). they count only what the yes removes:
- **gone for good:** rebuildable files, downloads, scratch, caches
- **to the trash:** frees space only when the trash is emptied
- **out of the working tree:** tracked files that git history keeps: the repo does not get smaller

**later** and **ask** rows get their own sums: the yes does not remove them. then the proposed catalog entries, the lessons and where each goes, and the **later** lines.

write each **ask** line as a question with what happens for each answer. nothing happens to an ask line without an answer. the one yes approves every other line; the user strikes the lines they do not want.

plan only (the user is away, or asked for a plan): write the plan to the wrap-up folder and stop there.

### 5. do it, in this order

1. **commit first.** commit the project's uncommitted repo files, so history holds everything that will be removed. note the hash. memory notes follow the workspace's own rule (life-os: `scripts/sync` commits `memory/`).
2. **library.** put each library item where its kind lives: a `git mv`, an extract, or an entry that points at a file left in place (`references/sorting.md`). an asset the project made straight in its home (a skill section, a tool) gets an entry only. a new home folder: add it to the homes list and the domain's `AGENTS.md` layout. strip anything personal from what goes into a public repo.
3. **fix readers.** every file that read a moved path, in every repo: update the ones you own, tell the owner of the others.
4. **catalog.** re-read `LIBRARY.md` just before you edit it (another wrap-up may have changed it). add the entries, and the `used in` lines for assets this project reused.
5. **lessons.** write each where it will be read: the skill's lessons, a playbook, the domain `AGENTS.md`, or the memory of the folder where that work happens.
6. **delete.** follow `references/deleting.md`.
7. **record.** in the project's record (brief, readme or decision file; make a short `README.md` if there is none): that it was wrapped up, the date, what was kept, where the library items went, the **later** lines, and the commit that holds everything removed. a project spread over several folders: the record goes where the published thing is described, the other records get one pointer line, and the **later** lines also go where the agent who will act on them reads (the memory of that folder). close the project's memory notes with one status line that names the paths that are gone; a memory note is a diary: do not rewrite its body. tell each thread what changed in its files.

### 6. check

- what shipped still rebuilds, without touching the delivered files: build into a temp folder or copy the delivered files aside first. if it cannot rebuild here (an app export), say so
- no reader points to a removed or moved path: search every repo and searched folder for each old path. a diary (a memory note, a log) may still name them when its status line says they are gone
- every catalog entry points to a path that exists
- no empty folders left behind

### 7. report

close with the user's change summary: CHANGES MADE (what moved where, what was deleted, the three totals, catalog entries), NOT TOUCHED (with why), CONCERNS (repos with unpushed commits that hold the project's lessons, **later** lines still open). commit only the files you changed. do not push unless the user asks.

## rules of thumb

- **one home per asset.** do not keep a library copy next to the project's copy: they drift apart. a new project that reuses an asset copies it into its own folder as a starting point; that is reuse, not a second home.
- **the history is the archive.** deleting a tracked file loses nothing: name the commit to restore from. write the lessons from the variants before they go.
- **a layout beats a picture.** keep the source that makes a deliverable, not only the render: the source is what the next project changes.
- **readers before moves.** a file that another repo reads (a job, a script, an end card) stays where it is until every reader is updated.
- **unsure means ask.** a wrong delete costs more than a second question.
