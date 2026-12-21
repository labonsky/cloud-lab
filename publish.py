"""One private, flat BookStack book. Preview by default."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from urllib import request, parse

MARK = "Managed by Git · OPCP · SHA256 "


def clean(value):
    return value.replace("\r\n", "\n").strip()


def wrap(body):
    return body + "\n\n---\n\n" + MARK + hashlib.sha256(body.encode()).hexdigest()


def documents():
    result = {}
    for path in sorted(Path("docs").glob("*.md")):
        if path.is_symlink() or not re.fullmatch(r"\d\d-[a-z0-9-]+\.md", path.name):
            raise ValueError(f"Invalid document path {path}")
        heading, _, body = path.read_text(encoding="utf-8").partition("\n")
        title = heading.removeprefix("# ").strip()
        body = clean(body)
        if (not heading.startswith("# " + path.name[:2] + " ") or not body
                or len(title) > 180 or title in result or MARK in body):
            raise ValueError(f"Check heading, content or duplicate in {path}")
        result[title] = wrap(body)
    if not result:
        raise ValueError("No pages in docs/")
    return result


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def client():
    url = os.environ["BOOKSTACK_URL"].rstrip("/")
    parts = parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query or parts.fragment:
        raise ValueError("Use the canonical HTTPS BookStack base URL")
    auth = "Token " + os.environ["BOOKSTACK_TOKEN_ID"] + ":" + os.environ["BOOKSTACK_TOKEN_SECRET"]
    opener = request.build_opener(NoRedirect())

    def call(method, path, data=None):
        headers = {"Authorization": auth, "Accept": "application/json", "Content-Type": "application/json"}
        payload = json.dumps(data).encode() if data else None
        req = request.Request(url + "/api/" + path, payload, headers, method=method)
        with opener.open(req, timeout=25) as response:
            return json.load(response)
    return call


def sync(call, book_id, docs, apply=False):
    book = call("GET", f"books/{book_id}")
    if book["id"] != book_id or book["name"] != "OPCP Homelab":
        raise ValueError("Expected dedicated book OPCP Homelab")
    existing = {}
    for item in book["contents"]:
        name = item["name"]
        if item["type"] != "page" or name in existing or name not in docs:
            raise ValueError("Unexpected chapter, duplicate or unmatched page. Reconcile manually")
        existing[name] = item["id"]
    changes = []
    for name, md in docs.items():
        data = {"name": name, "markdown": md}
        if name not in existing:
            changes.append(("POST", "pages", dict(data, book_id=book_id)))
            continue
        path = f"pages/{existing[name]}"
        page = call("GET", path)
        old = clean(page.get("markdown") or "")
        body = old.rpartition("\n\n---\n\n" + MARK)[0]
        if (page["book_id"] != book_id or page["name"] != name or page.get("chapter_id")
                or not body or wrap(body) != old):
            raise ValueError(f"Manual change or unmanaged page in {name}")
        if old != md:
            changes.append(("PUT", path, data))
    for method, path, data in changes:
        print("Apply" if apply else "Plan", method, data["name"])
        if apply:
            call(method, path, data)
    print(len(changes), "changes")
    return len(changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="offline validation")
    mode.add_argument("--apply", action="store_true", help="publish changes")
    args = parser.parse_args()
    pages = documents()
    print(len(pages), "source pages")
    if not args.check:
        sync(client(), int(os.environ["BOOKSTACK_BOOK_ID"]), pages, args.apply)
