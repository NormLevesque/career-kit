#!/usr/bin/env python3
"""Privacy gate: fails if any file holds private data.

Usage: python3 tests/privacy_scan.py [ROOT] [--deny PATH]

Always flags email addresses (except example.com/org/net), phone numbers, Notion page and database
links or IDs. With --deny, also flags every regex in that YAML file's `terms:` list. Keep your deny
list outside this repo: it names the things you don't want published.
Last line: PRIVACY PASS|FAIL files=N hits=N
"""
from __future__ import annotations

import pathlib
import re
import sys

PATTERNS = {
    "email": re.compile(r"[\w.+-]+@(?!example\.(com|org|net)\b)[\w-]+\.[\w.]+"),
    "phone": re.compile(r"\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b"),
    "notion id": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\b[0-9a-f]{32}\b"),
    "notion link": re.compile(r"collection://|notion\.(so|com)/"),
}
SKIP_DIRS = {".git", "node_modules", "__pycache__"}
SKIP_SUFFIX = {".png", ".jpg", ".pdf", ".zip", ".pyc"}


def load_deny(path: pathlib.Path) -> list[re.Pattern]:
    terms = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("- "):
            t = line[2:].strip().strip("'\"")
            if t:
                terms.append(re.compile(t, re.IGNORECASE))
    return terms


def main(argv: list[str]) -> int:
    root = pathlib.Path(argv[0]) if argv and not argv[0].startswith("--") else pathlib.Path(__file__).resolve().parents[1]
    deny = load_deny(pathlib.Path(argv[argv.index("--deny") + 1])) if "--deny" in argv else []
    me = pathlib.Path(__file__).resolve()
    hits = files = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix in SKIP_SUFFIX or SKIP_DIRS & set(p.parts) or p.resolve() == me:
            continue
        if p.relative_to(root).parts[:2] == ("evals", "results"):  # local eval output, ignored by git
            continue
        files += 1
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            found = [k for k, rx in PATTERNS.items() if rx.search(line)] + ["deny list" for rx in deny if rx.search(line)]
            if found:
                hits += 1
                print(f"  {p.relative_to(root)}:{n}: {', '.join(sorted(set(found)))}")
    print(f"PRIVACY {'FAIL' if hits else 'PASS'} files={files} hits={hits}")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
