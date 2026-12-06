# /// script
# requires-python = ">=3.10"
# dependencies = ["httpx>=0.27", "cramjam>=2.8", "markdown>=3.6"]
# ///
"""push text, files and links into rami's elevenreader library.

elevenreader has no public api. this script uses the same private api as the
elevenreader.io web app (api.elevenlabs.io/v1/reader/...), signed in with the
firebase refresh token that the web app keeps in the browser.

commands:
  login     save the refresh token (from zen, or from stdin)
  push      add text or a file (markdown, txt, html, pdf, epub, docx)
  url       add a web page by its link
  list      show the newest reads in the library
  delete    remove one read by its id
  whoami    check the login
"""

from __future__ import annotations

import argparse
import base64
import glob
import html
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import httpx

API = "https://api.elevenlabs.io"
# the public firebase web key of elevenreader.io (it is also the key in the
# browser's "firebase:authUser:<key>:[DEFAULT]" storage entry)
FIREBASE_KEY = "AIzaSyDSJy4Xs8dz8NNlAImw1CKWbWl23JTf-F0"
AUTH_KEY = f"firebase:authUser:{FIREBASE_KEY}:[DEFAULT]"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "elevenreader"
TOKEN_FILE = CONFIG_DIR / "refresh_token"
AS_IS_TYPES = {".pdf", ".epub", ".docx", ".html", ".htm"}
TEXT_TYPES = {".md", ".markdown", ".txt", ".text", ""}


class LoginError(RuntimeError):
    pass


# --- login ---------------------------------------------------------------


def zen_storage_files() -> list[Path]:
    """every zen (firefox-based) localstorage db for elevenreader.io, newest first."""
    roots = [
        Path.home() / "Library/Application Support/zen/Profiles",
        Path.home() / ".zen",
        Path.home() / ".var/app/app.zen_browser.zen/.zen",
    ]
    found = []
    for root in roots:
        pattern = str(root / "*/storage/default/https+++elevenreader.io/ls/data.sqlite")
        found += [Path(p) for p in glob.glob(pattern)]
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def token_from_zen() -> str:
    """read the refresh token out of zen's localstorage without opening zen.

    firefox keeps localstorage in sqlite, often snappy-compressed. the db can be
    locked while zen runs, so read a copy.
    """
    import cramjam

    for db_path in zen_storage_files():
        with tempfile.TemporaryDirectory() as tmp:
            for part in glob.glob(str(db_path) + "*"):
                shutil.copy(part, tmp)
            db = sqlite3.connect(Path(tmp) / db_path.name)
            row = db.execute(
                "select compression_type, value from data where key = ?", (AUTH_KEY,)
            ).fetchone()
            db.close()
        if not row:
            continue
        compression, value = row
        raw = bytes(cramjam.snappy.decompress_raw(value)) if compression else bytes(value)
        user = json.loads(raw.decode("utf-8"))
        token = user.get("stsTokenManager", {}).get("refreshToken")
        if token:
            return token
    raise LoginError(
        "no elevenreader login found in zen. open https://elevenreader.io in zen and sign in, "
        "or pass a token with: login --stdin"
    )


def save_token(token: str) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(token)
    TOKEN_FILE.chmod(0o600)


def exchange(refresh_token: str) -> dict:
    r = httpx.post(
        f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_KEY}",
        data={"grant_type": "refresh_token", "refresh_token": refresh_token},
        timeout=30,
    )
    if r.status_code != 200:
        raise LoginError(f"token refresh failed ({r.status_code}): {r.text[:200]}")
    return r.json()


def access_token() -> str:
    """a fresh id token. uses the saved refresh token, then zen as a fallback."""
    tried = []
    if TOKEN_FILE.exists():
        tried.append(("saved", TOKEN_FILE.read_text().strip()))
    try:
        tried.append(("zen", token_from_zen()))
    except LoginError:
        pass
    if not tried:
        raise LoginError("not logged in. run: elevenreader.py login")
    last = None
    for _, token in tried:
        try:
            resp = exchange(token)
        except LoginError as e:
            last = e
            continue
        new_refresh = resp.get("refresh_token", token)
        if not TOKEN_FILE.exists() or TOKEN_FILE.read_text().strip() != new_refresh:
            save_token(new_refresh)
        return resp["id_token"]
    raise LoginError(f"{last}. sign in again at https://elevenreader.io, then run: login")


def client() -> httpx.Client:
    return httpx.Client(
        base_url=API,
        headers={"Authorization": f"Bearer {access_token()}"},
        timeout=120,
    )


def jwt_claims(token: str) -> dict:
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


# --- text to a document --------------------------------------------------

FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.S)
WIKILINK = re.compile(r"!?\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
TIMESTAMP = re.compile(r"^\s*\[?\(?\d{1,2}:\d{2}(?::\d{2})?\)?\]?\s*", re.M)


def clean_markdown(text: str, keep_timestamps: bool) -> str:
    """strip what a listener should not hear: frontmatter, wiki-link syntax,
    obsidian comments, embeds and (by default) transcript timestamps."""
    text = text.replace("\r\n", "\n")
    text = FRONTMATTER.sub("", text, count=1)
    text = re.sub(r"%%.*?%%", "", text, flags=re.S)
    text = WIKILINK.sub(lambda m: m.group(2) or m.group(1), text)
    if not keep_timestamps:
        # "**[01:23] Rami:**" and "[01:23]" style stamps at the start of a line
        text = re.sub(r"^(\s*\*{0,2})\[\d{1,2}:\d{2}(?::\d{2})?\]\s*", r"\1", text, flags=re.M)
        text = TIMESTAMP.sub("", text)
    return text.strip() + "\n"


def first_heading(text: str) -> str | None:
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else None


def to_html(markdown_text: str, title: str) -> str:
    import markdown

    body = markdown.markdown(markdown_text, extensions=["extra", "sane_lists"])
    if not re.match(r"\s*<h1", body):
        body = f"<h1>{html.escape(title)}</h1>\n{body}"
    return (
        "<!doctype html>\n<html><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title></head>\n<body>\n{body}\n</body></html>\n"
    )


def safe_filename(title: str) -> str:
    name = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", title).strip()
    return (name or "untitled")[:120]


# --- api -----------------------------------------------------------------


def add_file(c: httpx.Client, filename: str, data: bytes) -> dict:
    for attempt in range(4):
        r = c.post("/v1/reader/reads/add/v2", files={"from_document": (filename, data)})
        if r.status_code == 429:
            time.sleep(3 * (attempt + 1))
            continue
        break
    if r.status_code >= 400:
        raise RuntimeError(f"upload failed ({r.status_code}): {r.text[:400]}")
    return r.json()


def get_read(c: httpx.Client, read_id: str) -> dict | None:
    """the read, or None while the server has not stored it yet."""
    r = c.get(f"/v1/reader/reads/{read_id.replace(':', '%3A')}")
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def wait_ready(c: httpx.Client, added: dict, seconds: int = 120) -> dict:
    """poll until the read is processed. uploaded files can return 404 for a
    few seconds before they appear, so keep the add response until then."""
    read, end = added, time.time() + seconds
    while read.get("creation_status") not in ("finished", "failed") and time.time() < end:
        time.sleep(2)
        read = get_read(c, added["read_id"]) or read
    return read


def summary(read: dict) -> dict:
    keys = ["read_id", "title", "creation_status", "word_count", "char_count", "language"]
    out = {k: read[k] for k in keys if k in read}
    out["open"] = "https://elevenreader.io/library"
    return out


# --- commands ------------------------------------------------------------


def cmd_login(args) -> None:
    token = sys.stdin.read().strip() if args.stdin else token_from_zen()
    resp = exchange(token)
    save_token(resp.get("refresh_token", token))
    claims = jwt_claims(resp["id_token"])
    print(json.dumps({"logged_in_as": claims.get("email"), "saved_to": str(TOKEN_FILE)}))


def cmd_whoami(args) -> None:
    claims = jwt_claims(access_token())
    print(json.dumps({"email": claims.get("email"), "user_id": claims.get("user_id")}))


def cmd_push(args) -> None:
    if args.source == "-":
        raw, ext, stem = sys.stdin.read(), ".md", None
    else:
        path = Path(args.source).expanduser()
        if not path.is_file():
            sys.exit(f"no such file: {path}")
        ext, stem = path.suffix.lower(), path.stem
        if ext in AS_IS_TYPES:
            # pdf, epub, docx and html go up as they are. elevenreader picks the
            # title from the content (a docx gets its first line); --title only
            # renames the uploaded file
            name = safe_filename(args.title) + ext if args.title else path.name
            if args.dry_run:
                print(f"would upload {path} as {name}")
                return
            upload(name, path.read_bytes())
            return
        if ext not in TEXT_TYPES:
            sys.exit(f"unsupported file type: {ext or 'none'}")
        raw = path.read_text(errors="replace")

    text = clean_markdown(raw, args.keep_timestamps)
    if not text.strip():
        sys.exit("the text is empty")
    title = args.title or first_heading(text) or stem or text.splitlines()[0][:80]
    doc = to_html(text, title)
    if args.dry_run:
        print(doc)
        return
    upload(safe_filename(title) + ".html", doc.encode("utf-8"))


def upload(name: str, data: bytes) -> None:
    with client() as c:
        read = add_file(c, name, data)
        print(json.dumps(summary(wait_ready(c, read)), indent=2))


def cmd_url(args) -> None:
    with client() as c:
        r = c.post("/v1/reader/reads/add/v2", data={"from_url": args.url})
        if r.status_code >= 400:
            sys.exit(f"adding the link failed ({r.status_code}): {r.text[:400]}")
        print(json.dumps(summary(wait_ready(c, r.json())), indent=2))


def cmd_list(args) -> None:
    with client() as c:
        r = c.get("/v1/reader/reads", params={"page_size": args.limit})
        r.raise_for_status()
        reads = r.json().get("reads", [])
    for it in reads[: args.limit]:
        added = time.strftime("%Y-%m-%d %H:%M", time.localtime(it.get("added_at_unix") or 0))
        print(f"{added}  {it['read_id']}  {it.get('title', '')}")


def cmd_delete(args) -> None:
    with client() as c:
        read = get_read(c, args.read_id) or {}
        r = c.delete(f"/v1/reader/reads/{args.read_id.replace(':', '%3A')}")
        r.raise_for_status()
    print(json.dumps({"deleted": args.read_id, "title": read.get("title")}))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("login", help="save the refresh token")
    s.add_argument("--stdin", action="store_true", help="read the refresh token from stdin instead of zen")
    s.set_defaults(fn=cmd_login)

    s = sub.add_parser("whoami", help="check the login")
    s.set_defaults(fn=cmd_whoami)

    s = sub.add_parser("push", help="add text or a file")
    s.add_argument("source", help="a file path, or - for stdin")
    s.add_argument("--title", help="title in the library (default: first # heading, else the file name)")
    s.add_argument("--keep-timestamps", action="store_true", help="keep [mm:ss] stamps in transcripts")
    s.add_argument("--dry-run", action="store_true", help="print the html that would be sent, send nothing")
    s.set_defaults(fn=cmd_push)

    s = sub.add_parser("url", help="add a web page by its link")
    s.add_argument("url")
    s.set_defaults(fn=cmd_url)

    s = sub.add_parser("list", help="show the newest reads")
    s.add_argument("--limit", type=int, default=10)
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("delete", help="remove one read by its id")
    s.add_argument("read_id")
    s.set_defaults(fn=cmd_delete)

    args = p.parse_args()
    try:
        args.fn(args)
    except LoginError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
