# sorting: the hard cases

## shipped and reusable at once

the source of what shipped is often the best reusable asset (the thumbnail layout, the poster build). moving it breaks the project's rebuild and every reader of it.

- leave it in place. the catalog entry points at it and says "copy it into the new project to reuse it; never edit it in place"
- extract a clean template into the asset's home only when a second project reuses it, or the user asks. then the original stays as the project's record

## extract a part

the reusable part may be inside a file: a palette in a poster's css, a function in a project script.
1. cut the part into its home (a `.css` for the palette, a skill script for the function)
2. make the project read it from there
3. rebuild and compare with the delivered files: the output must not change
4. count it in the plan as an extract, not as a move

if the project cannot be changed safely (it is shipped and has no build check), leave the project as it is: write the part into its home as a new file, and point the entry at both.

## good method, project-bound code

a script that holds a real method but has this project's paths written in (a shorts look script with the video's folder in it): the method is a **lesson** or a task for the tool that owns that work ("make it a cutroom command"). the file is **later** or **delete**. turning it into a general tool is new work: put it in the plan as an **ask**, not as a move.

## keep until

files that only unfinished parts need (shorts not yet exported, a test still running) are **later**: "delete when <event>". write the later lines into the project's record, so the next agent finds them.

## the delivered format

- the delivered format stays, even when it rebuilds (the print pdfs, the upload jpgs, the published master). proofs and intermediates go
- when the domain's `AGENTS.md` or playbook lists a file kind in a project folder, follow it, or change that line in the same commit
- a large shipped master that the platform also holds is **keep**, with the condition in the reason ("unless the youtube copy is enough"): no ask needed

## sidecars

files that belong to one main file (a transcript next to a project, a `.built.html` next to a render, a backup `project.json.before-x`) follow their main file: kept with it, deleted with it.

## variants

unchosen variants are **delete** once their lessons are written down: what the user picked, what they rejected and in which words. in a repo they stay in git history; outside a repo there is no history, so they go to the trash. a variant the user may still want ("keep the shorts") is **keep** or **later**, never delete. a version the user asked for by name ("make a full version too") is **ask**, even if another version shipped.

## raw footage

keep raw recordings, and do not ask, unless deleting them would free real space (their private size is large) or the user asks about them. when other projects are clones of a recording, deleting it frees nothing.

## a stand-in for a real asset

the project used a placeholder because the real thing was missing (a crop for the channel avatar, a sample logo). ask the user for the real one; when it arrives, it goes to its home with an entry.

## other people

a face, name, voice or quote of someone who is not the user: reusable only within what they agreed to. write that limit in the entry's `needs` line, or keep it out of the library. blur private details (a handle, an email) before an asset goes in.

## overlapping homes

when an asset fits more than one home (brand rules fit the brand folder, the community folder and memory), choose the one the next agent doing that kind of work will read. point to it from the others with one line.

## the plan's sizes for knowledge

a lesson has no file size: write "+n lines in <file>".
