# deleting safely

## what deleting really frees

- **apfs clones.** macos apps and tools often copy a big file or package as a clone: the copies share their disk blocks. `du` and finder show each copy at full size, but deleting one copy frees only its private bytes. the inventory prints both sizes. use the private size in the plan, and say: "a clone frees almost nothing until every copy of it is gone". never propose deleting raw footage to free space when other projects are clones of it: it frees nothing
- **tracked files.** `git rm` takes them out of the working tree. the repo's history keeps them, so the disk gets nothing back. that is the point: the history is the archive
- **the trash.** frees space only when it is emptied. say so in the report

## how to delete each kind

| kind | how |
|------|-----|
| tracked in a repo | `git rm`. name the commit that still holds them |
| ignored in a repo: caches and build output | plain `rm` |
| ignored in a repo: anything else | the trash |
| untracked in a repo | it is not in the history: rebuildable, `rm`; else the trash |
| outside the repos, rebuildable or downloadable again | `rm` (write the source url in the record for downloads) |
| outside the repos, not rebuildable | the trash (macos: move it to `~/.Trash/`). for apfs clones the trash costs no space, so it is always safe |

## before you delete

- **open files.** check the app that owns the files first (`pgrep -fl "Screen Studio"`), then `lsof +D <path>` for small folders. some apps keep handles open after a project closes
- **readers.** search every repo for the path once more (the inventory's refs). a reader found now means stop and update it first
- **the record.** the commit hash that holds the tracked files, and the source of anything downloaded

## checks that do not destroy what they check

a build often writes into the folder of the delivered files: it overwrites them and brings back the renders you just deleted.
- copy the delivered files aside, or build into a temp folder, then compare
- when the build always writes outputs you deleted, add them to `.gitignore`
- when the deliverable comes from an app export the agent cannot run, say "not rebuilt here" in the report
