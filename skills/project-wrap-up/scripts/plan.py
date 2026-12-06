# /// script
# requires-python = ">=3.9"
# ///
"""turn the inventory and your labels into the plan's table and its totals.

labels file: one line per rule, tab-separated, first match wins. lines starting with # are notes.
  <pattern>  <label>  <owner>  <action>  <reason>
    pattern  a path or glob, matched against each inventory path (~ works). a folder's label covers what is inside
    label    keep | library | lesson | later | delete | ask
    action   what the yes does: none, rm, trash, git rm, move <to>, extract <to>, entry, or free text
inventory rows with no rule are listed as "unlabeled", so nothing is missed.

the totals count only what the yes removes, by action, with the private size (what it really frees):
  gone for good   rm
  to the trash    trash (frees space when the trash is emptied)
  out of the tree git rm (the repo history keeps it; the repo does not shrink)
later and ask rows are summed on their own lines: the yes does not remove them.

usage:
  uv run plan.py tmp/<slug>-wrap-up/inventory.json tmp/<slug>-wrap-up/labels.tsv > tmp/<slug>-wrap-up/plan-table.md
"""

import fnmatch
import json
import os
import sys
from pathlib import Path

ORDER = ["keep", "library", "lesson", "later", "delete", "ask"]


def human(n):
    for unit in ("B", "K", "M", "G", "T"):
        if abs(n) < 1024 or unit == "T":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


def load_rules(path):
    rules = []
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 5:
            sys.exit(f"labels: need 5 tab-separated fields: {line!r}")
        pattern, label, owner, action, reason = (x.strip() for x in parts[:5])
        if label not in ORDER:
            sys.exit(f"labels: unknown label {label!r} in {line!r}")
        rules.append((os.path.expanduser(pattern).rstrip("/"), label, owner, action, reason))
    return rules


def match(path, rules):
    for r in rules:
        if path == r[0] or fnmatch.fnmatch(path, r[0]):
            return r
    return None


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    rows = [r for r in json.loads(Path(sys.argv[1]).read_text()) if not r.get("missing")]
    rules = load_rules(sys.argv[2])
    # resolve each row to absolute, so rules can use either form
    for r in rows:
        r["abs"] = str(Path(r["path"]).expanduser().resolve()) if not r["path"].startswith("/") else r["path"]

    def labeled(r):
        return match(r["path"], rules) or match(r["abs"], rules)

    rule_of = {r["abs"]: labeled(r) for r in rows}
    chosen, covered = [], []
    for r in sorted(rows, key=lambda r: len(r["abs"])):
        if any(r["abs"].startswith(c + "/") for c in covered):
            continue  # a parent row already carries the label
        rule = rule_of[r["abs"]]
        if rule:
            chosen.append((r, rule))
            covered.append(r["abs"])
            continue
        # no rule: a folder opens up when something inside it has a rule; else it is one unlabeled row
        inside = [x for x in rows if x["abs"].startswith(r["abs"] + "/")]
        if not any(rule_of[x["abs"]] for x in inside):
            chosen.append((r, None))
            covered.append(r["abs"])

    groups = {k: [] for k in ORDER + ["unlabeled"]}
    for r, rule in chosen:
        groups[rule[1] if rule else "unlabeled"].append((r, rule))

    print("| label | path | owner | size | action | reason |")
    print("|-------|------|-------|------|--------|--------|")
    for label in ORDER + ["unlabeled"]:
        for r, rule in sorted(groups[label], key=lambda x: x[0]["path"]):
            size = human(r["private"]) if r["private"] == r["apparent"] else f"{human(r['apparent'])} / {human(r['private'])}"
            owner, action, reason = (rule[2], rule[3], rule[4]) if rule else ("?", "?", "no rule matched")
            print(f"| {label} | `{r['path']}` | {owner} | {size} | {action} | {reason} |")

    def total(pred):
        return sum(r["private"] for g in groups.values() for r, rule in g if rule and pred(rule))

    print()
    print(f"- **gone for good:** {human(total(lambda x: x[1] == 'delete' and x[3] == 'rm'))}")
    print(f"- **to the trash:** {human(total(lambda x: x[1] == 'delete' and x[3] == 'trash'))} (frees space when the trash is emptied)")
    print(f"- **out of the working tree:** {human(total(lambda x: x[1] == 'delete' and x[3] == 'git rm'))} (git history keeps it; the repo does not shrink)")
    print(f"- not removed by the yes: later {human(total(lambda x: x[1] == 'later'))}, ask {human(total(lambda x: x[1] == 'ask'))}")
    odd = [r["path"] for g in groups.values() for r, rule in g if rule and rule[1] == "delete" and rule[3] not in ("rm", "trash", "git rm")]
    if odd:
        print(f"- delete rows with another action (not in the totals): {', '.join(odd)}")
    if groups["unlabeled"]:
        print(f"- **unlabeled:** {len(groups['unlabeled'])} rows. give each a rule before you show the plan")


if __name__ == "__main__":
    main()
