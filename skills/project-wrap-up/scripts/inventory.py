# /// script
# requires-python = ">=3.9"
# ///
"""inventory a finished project's files, so each one can be sorted: keep, library, lesson, later, delete or ask.

for every item it prints:
  apparent  the size on disk as du and finder show it
  private   on apfs (macos): the bytes that deleting this item alone would free. clones share their blocks,
            so a 12G copy of a recording can have 2M private. elsewhere it equals apparent
  git       tracked, tracked+changed, untracked, ignored, or outside (no repo given holds it)
  changed   the last change date
  hint      when it looks rebuildable or temporary. a hint only: the plan decides
  readers   files in the repos that name it: sure hits by path, maybe hits by name only

run it from the workspace root. no dependencies beyond python and git.

usage:
  uv run inventory.py <path> [<path> ...] [--repo <repo> ...] [--depth 1] [--depth-for <path> <n>] [--json out.json]
    --repo        a repo to search for readers. give every repo the project touched. default: the repo of the current folder
    --depth       how deep to list inside each folder (0 = only the paths given). default 1
    --depth-for   a different depth for one path, e.g. --depth-for design/posters/x 2
    --json        also write the rows as json, for plan.py
    --search      a folder outside the repos whose text files may read the project's files (its work folder, its
                  scripts). searched with grep, packages skipped
    --scan ROOT --since YYYY-MM-DD [--until YYYY-MM-DD]
                  also list the items directly in ROOT changed in that range (loose temp files, downloads)
a temp folder (/tmp) is one row unless --depth-for opens it. a folder's date is its newest file inside.
a macos package (.screenstudio, .app, .fcpbundle, ...) is one item: its insides are not listed.
"""

import argparse
import ctypes
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PACKAGES = {".screenstudio", ".app", ".fcpbundle", ".fcpxmld", ".photoslibrary", ".logicx", ".band", ".key",
            ".pages", ".numbers", ".bundle", ".xcodeproj", ".xcworkspace", ".pkg", ".rtfd", ".imovielibrary"}

HINTS = [
    (re.compile(r"(^|/)(__pycache__|node_modules|\.venv|\.cache|\.next|\.ruff_cache|\.pytest_cache|\.mypy_cache)(/|$)"), "cache"),
    (re.compile(r"(^|/)(check|compare)([-_][^/]*)?\.(png|jpg)$"), "render check sheet"),
    (re.compile(r"\.built\.html$"), "build intermediate"),
    (re.compile(r"\.(log|tmp|pyc)$"), "log or temp file"),
    (re.compile(r"\.(before|bak|orig)[-.\w]*$|\.before-[\w-]+$"), "backup copy"),
]
BUILD_DIRS = {"renders", "out", "build", "dist", "output"}
# names too common to mean this file when found alone
COMMON_NAMES = {"readme.md", "brief.md", "notes.md", "agents.md", "claude.md", "index.html", "build.py", "render.py",
                "main.py", "app.py", "package.json", "project.json", "meta.json", "compare.png", "style.css",
                "poster.html", "cachedir.tag", "metadata.json", "config.json", "settings.json"}
BUILD_FILES = ("build.py", "build.sh", "render.py", "Makefile", "package.json")


# ---------- sizes ----------

class _AttrList(ctypes.Structure):
    _fields_ = [("bitmapcount", ctypes.c_ushort), ("reserved", ctypes.c_uint16), ("commonattr", ctypes.c_uint32),
                ("volattr", ctypes.c_uint32), ("dirattr", ctypes.c_uint32), ("fileattr", ctypes.c_uint32),
                ("forkattr", ctypes.c_uint32)]


_libc = None
if sys.platform == "darwin":
    try:
        _libc = ctypes.CDLL("libc.dylib", use_errno=True)
    except OSError:
        _libc = None


def private_bytes(path: str):
    """apfs private size (ATTR_CMNEXT_PRIVATESIZE), or None where it is not known."""
    if _libc is None:
        return None
    al = _AttrList(5, 0, 0, 0, 0, 0, 0x00000008)
    buf = ctypes.create_string_buffer(64)
    # FSOPT_NOFOLLOW | FSOPT_ATTR_CMN_EXTENDED
    if _libc.getattrlist(path.encode(), ctypes.byref(al), buf, 64, 0x1 | 0x20) != 0:
        return None
    return int.from_bytes(buf.raw[4:12], "little", signed=True)


def newest(p: Path) -> float:
    """a file's change time, or the newest change time of anything inside a folder."""
    own = p.lstat().st_mtime
    if not p.is_dir() or p.is_symlink():
        return own
    # a folder's own date changes when a file inside is deleted, so use its newest file
    t = None
    for r, _, fs in os.walk(p):
        for f in fs:
            try:
                m = os.lstat(os.path.join(r, f)).st_mtime
            except OSError:
                continue
            t = m if t is None else max(t, m)
    return own if t is None else t


def sizes(p: Path):
    """(apparent, private) in bytes. apparent uses allocated blocks, so sparse files count right."""
    files = [p] if not p.is_dir() or p.is_symlink() else [
        Path(r) / f for r, _, fs in os.walk(p) for f in fs]
    app = priv = 0
    for f in files:
        try:
            st = f.lstat()
        except OSError:
            continue
        if f.is_symlink():
            continue
        a = st.st_blocks * 512
        app += a
        pb = private_bytes(str(f))
        priv += a if pb is None else pb
    return app, priv


def human(n: int) -> str:
    for unit in ("B", "K", "M", "G", "T"):
        if abs(n) < 1024 or unit == "T":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


SEARCH_DIRS = []


# ---------- git ----------

def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def repo_of(p: Path, repos):
    rp = p.resolve()
    for repo in repos:
        try:
            return repo, rp.relative_to(repo)
        except ValueError:
            continue
    return None, None


def git_state(p: Path, repos) -> str:
    repo, rel = repo_of(p, repos)
    if repo is None:
        return "outside"
    if subprocess.run(["git", "check-ignore", "-q", str(rel) + ("/" if p.is_dir() else "")], cwd=repo).returncode == 0:
        return "ignored"
    if not run(["git", "ls-files", "--", str(rel)], cwd=repo):
        return "untracked"
    return "tracked+changed" if run(["git", "status", "--porcelain", "--", str(rel)], cwd=repo) else "tracked"


def readers(p: Path, repos, cache):
    """(sure, maybe): files that name the item by its path, and files that name it only by its name."""
    repo, rel = repo_of(p, repos)
    own = (repo / rel) if repo else None
    if rel is not None:
        needles = [str(rel)]
    else:
        home = str(Path.home())
        rp = str(p.resolve())
        needles = ["/".join(p.parts[-2:])] + ([rp.replace(home, "~", 1)] if rp.startswith(home) else [])
    sure, maybe = set(), set()

    def search(needle):
        key = needle
        if key not in cache:
            hits = []
            for r in repos:
                out = run(["git", "grep", "-l", "-F", "--untracked", "--", needle], cwd=r)
                hits += [str(r / f) for f in out.splitlines() if f]
            for d in SEARCH_DIRS:
                cmd = ["grep", "-rlIF"] + [f"--exclude-dir=*{x}" for x in PACKAGES] + ["--", needle, str(d)]
                hits += [f for f in run(cmd).splitlines() if f]
            cache[key] = hits
        return cache[key]

    def not_own(f):
        return not (own and (f == str(own) or f.startswith(str(own) + "/")))

    for n in needles:
        if len(n) >= 8:
            sure.update(f for f in search(n) if not_own(f))
    name = p.name
    stem = name.split(".")[0]
    plain = stem.isalpha()  # one plain word ("candidates", "output.mp4") is too common to mean this file
    distinctive = len(name) >= 10 and not name.startswith(".") and name.lower() not in COMMON_NAMES and not plain
    if distinctive and name not in needles:
        maybe.update(f for f in search(name) if not_own(f) and f not in sure)
    return sorted(sure), sorted(maybe)


# ---------- hints ----------

def hint(p: Path) -> str:
    s = str(p)
    for rx, why in HINTS:
        if rx.search(s):
            return why
    if p.is_file() and p.suffix in (".png", ".jpg", ".jpeg", ".pdf", ".webp"):
        if p.with_suffix(".html").exists():
            return f"render of {p.with_suffix('.html').name} (check if it shipped)"
        parent = p.parent
        if parent.name in BUILD_DIRS and any((parent.parent / b).exists() for b in BUILD_FILES + ("index.html",)) \
                or parent.name in BUILD_DIRS and any(parent.parent.glob("*.html")):
            return "build output (check if it shipped)"
    if s.startswith(("/tmp/", "/private/tmp/")) or "/tmp/" in s and "/life-os/tmp/" not in s:
        return "temp folder"
    if p.suffix in PACKAGES:
        return "package"
    return ""


# ---------- walk ----------

def walk(p: Path, depth: int):
    yield p
    if depth > 0 and p.is_dir() and not p.is_symlink() and p.suffix not in PACKAGES:
        for child in sorted(p.iterdir()):
            if child.name != ".DS_Store":
                yield from walk(child, depth - 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--depth", type=int, default=1)
    ap.add_argument("--depth-for", nargs=2, action="append", default=[], metavar=("PATH", "N"))
    ap.add_argument("--json")
    ap.add_argument("--search", action="append", default=[])
    ap.add_argument("--scan", action="append", default=[])
    ap.add_argument("--since")
    ap.add_argument("--until")
    a = ap.parse_args()
    if a.scan and not a.since:
        ap.error("--scan needs --since")

    repos = [Path(r).expanduser().resolve() for r in a.repo] or [Path(run(["git", "rev-parse", "--show-toplevel"]) or ".").resolve()]
    depth_for = {str(Path(p).expanduser().resolve()): int(n) for p, n in a.depth_for}
    SEARCH_DIRS.extend(Path(d).expanduser().resolve() for d in a.search)
    paths = list(a.paths)
    if a.scan:
        since = datetime.date.fromisoformat(a.since)
        until = datetime.date.fromisoformat(a.until) if a.until else datetime.date.today()
        for root in a.scan:
            for child in sorted(Path(root).expanduser().iterdir()):
                try:
                    d = datetime.date.fromtimestamp(newest(child))
                except OSError:
                    continue
                if since <= d <= until and child.name != ".DS_Store":
                    paths.append(str(child))
    seen = set()
    paths = [x for x in paths if not (str(Path(x).expanduser().resolve()) in seen or seen.add(str(Path(x).expanduser().resolve())))]
    rows, cache = [], {}
    for given in paths:
        root = Path(given).expanduser()
        if not root.exists():
            rows.append({"path": str(root), "missing": True, "top": True})
            continue
        is_temp = str(root.resolve()).startswith(("/tmp/", "/private/tmp/"))
        for p in walk(root, depth_for.get(str(root.resolve()), 0 if is_temp else a.depth)):
            app, priv = sizes(p)
            sure, maybe = readers(p, repos, cache)
            rows.append({
                "path": str(p), "top": p == root,
                "kind": "link" if p.is_symlink() else ("package" if p.suffix in PACKAGES else ("dir" if p.is_dir() else "file")),
                "apparent": app, "private": priv,
                "git": git_state(p, repos),
                "changed": datetime.date.fromtimestamp(newest(p)).isoformat(),
                "hint": hint(p), "readers": sure, "maybe_readers": maybe,
            })

    def short(f):
        for r in repos:
            if f.startswith(str(r) + "/"):
                return (r.name + ":" if len(repos) > 1 else "") + f[len(str(r)) + 1:]
        return f

    w = min(max([len(r["path"]) for r in rows] + [10]), 90)
    print("repos searched for readers: " + ", ".join(str(r) for r in repos) + "\n")
    print(f"{'path':{w}}  {'apparent':>8}  {'private':>8}  {'git':15}  {'changed':10}  {'readers':>7}  hint / read by")
    for r in rows:
        path = r["path"] if len(r["path"]) <= w else "..." + r["path"][-(w - 3):]
        if r.get("missing"):
            print(f"{path:{w}}  missing")
            continue
        by = ", ".join(short(f) for f in r["readers"][:3]) + (f" (+{len(r['readers']) - 3})" if len(r["readers"]) > 3 else "")
        mb = (f"maybe: " + ", ".join(short(f) for f in r["maybe_readers"][:2]) +
              (f" (+{len(r['maybe_readers']) - 2})" if len(r["maybe_readers"]) > 2 else "")) if r["maybe_readers"] else ""
        note = "; ".join(x for x in (r["hint"], by, mb) if x)
        count = f"{len(r['readers'])}" + (f"+{len(r['maybe_readers'])}?" if r["maybe_readers"] else "")
        print(f"{path:{w}}  {human(r['apparent']):>8}  {human(r['private']):>8}  {r['git']:15}  {r['changed']:10}  {count:>7}  {note}")

    tops = [r for r in rows if r.get("top") and not r.get("missing")]
    print(f"\ntotal of the paths given: {human(sum(r['apparent'] for r in tops))} apparent, "
          f"{human(sum(r['private'] for r in tops))} private")
    by_git = {}
    for r in tops:
        g = by_git.setdefault(r["git"], [0, 0])
        g[0] += r["apparent"]
        g[1] += r["private"]
    for g, (ap_, pv) in sorted(by_git.items()):
        print(f"  {g:15} {human(ap_):>8} apparent  {human(pv):>8} private")
    if _libc is None:
        print("  (private size not available on this system: it equals apparent here)")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
