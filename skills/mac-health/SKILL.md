---
name: mac-health
description: Diagnose a busy, hot or sluggish Mac, high background CPU, or apparent idle battery drain. Sample processes over time and investigate Spotlight, iCloud Drive, Syncthing, Photos, Apple Intelligence and other active apps.
---

# Mac health

Run on the affected Mac. Keep the audit read-only and on demand. Never restart services, change preferences or exclusions, clear caches, or trigger sync or reindexing during diagnosis. Keep raw logs, filenames, account data and command arguments out of the report.

## Establish the workload

Confirm the machine with `scutil --get ComputerName`. Check uptime, free space on the data volume and current power source. From this skill's directory run:

```sh
uptime
df -h /System/Volumes/Data
pmset -g batt
uv run --no-project scripts/sample.py
```

The default takes 13 readings ten seconds apart. Keep other diagnostic work out of this window. Describe visible foreground work, builds, simulators or backups. Only call it idle if known. If the Mac is busy, recommend a repeat after the workload finishes. For a quick check use `--samples 4 --interval 5` and label the shorter window.

Each reading sums macOS ps CPU estimates by executable across users. A core is 100%. The last column counts readings at or above 10% of one core, a screening aid only. Missing processes contribute zero. The two tables overlap. Prefer repeated readings over spikes. CPU alone cannot measure energy, disk traffic, or memory pressure. If the symptom persists with little CPU, check Activity Monitor's Memory Pressure, Disk or Energy view as appropriate.

## Follow the evidence

Investigate the dominant process or the reported symptom. Bound follow-ups to short windows. If access is limited, say what remains unknown. Do not request elevated access by default.

- For a busy executable, identify live PIDs with `ps -Ac -o pid=,ppid=,pcpu=,comm=`. For a relevant PID, compare two `lsof -nP -a -p PID -d 0-9999 -Fn` snapshots ten seconds apart. Filter locally to regular work files and summarize recurring parent directories. An open file is a lead. Confirm ongoing activity with changing files, progress counters or matching logs before naming a cause. Avoid broad directory scans on a busy machine.
- For Spotlight, run `mdutil -as`. Distinguish queries from indexing with a short local log sample, e.g. `/usr/bin/log show --last 20s --style compact --predicate 'process == "mds_stores" OR process == "mds"'`. Aggregate categories and identifiable clients locally. Log counts do not measure CPU time. Check worker activity and recent changes under suspected build or sync roots. Only suggest targeted exclusions for confirmed disposable output. Preserve documents, source and debug symbols. Use mac-spotlight for a separate exclusion review if available.
- For iCloud Drive, compare pending counts or progress from Finder or `brctl status` twice a minute apart when supported. Bound each CLI call to ten seconds and summarize locally. File Provider and CloudKit serve multiple clients. Missing or unchanged counts alone cannot establish a stuck queue or that every file is uploaded.
- For Syncthing, use the local folder status view or `scripts/vault-sync status` from the workspace root where available. Compare pending files, errors and peer connectivity over the same interval. Check whether the two sync tools cover the same paths before suggesting a conflict. A missing process only describes this window.
- For Photos, media analysis or intelligence processes, correlate with recent imports, updates or visible app progress. Look for a decline after the job ends before suggesting intervention.

Report the host, window, strongest sustained consumer, and whether it explains the symptom. Separate direct evidence from hypotheses. Recommend the smallest useful next step, including waiting when work is progressing, and state how to verify it with a comparable sample.
