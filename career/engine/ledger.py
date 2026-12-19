#!/usr/bin/env python3
"""Validate and query the Career Claims Ledger and Story Bank.

Usage:
  python3 career/engine/ledger.py check            # schema + references + staleness; exit 1 on errors
  python3 career/engine/ledger.py gaps             # claims with status=needed
  python3 career/engine/ledger.py stale [--days N] # current-role claims not verified in N days (default 90)
  python3 career/engine/ledger.py find <text|tag>  # search statements, ids, tags
  python3 career/engine/ledger.py show <id>        # print one claim
"""
from __future__ import annotations

import datetime as dt
import re
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
from careerlib import load_ledger, load_stories  # noqa: E402

REQUIRED = ["id", "statement", "company", "period", "ownership", "source", "verified",
            "confidence", "tier", "usage", "status"]
ENUMS = {
    "ownership": {"owned", "led", "co-led", "partnered", "authored", "contributed"},
    "confidence": {"high", "medium", "low"},
    "tier": {1, 2, 3},
    "usage": {"resume", "interview", "never"},
    "status": {"active", "retired", "needed"},
}
STORY_STATUS = {"draft", "reviewed", "retired"}


def as_date(v) -> dt.date | None:
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        return None


def check() -> int:
    led = load_ledger()
    errs, warns = [], []
    ids = set()
    valid_cos = {r["company"] for r in led.get("roles", [])} | {"Education", "General"}
    for r in led.get("roles", []):
        for k in ("start", "end"):
            v = str(r.get(k, ""))
            if not (re.fullmatch(r"\d{4}(-\d{2})?", v) or (k == "end" and v.lower() == "present")):
                errs.append(f"role {r.get('company')} / {r.get('title')}: {k} must be YYYY-MM or YYYY"
                            + (" or present" if k == "end" else "") + f", not {v!r}")
    for i, c in enumerate(led.get("claims", [])):
        cid = c.get("id", f"#{i}")
        if c.get("company") and c["company"] not in valid_cos:
            errs.append(f"{cid}: company={c['company']!r} not in roles (+ Education, General)")
        for k in REQUIRED:
            if k not in c or c[k] in (None, ""):
                errs.append(f"{cid}: missing {k}")
        for k, allowed in ENUMS.items():
            if k in c and c[k] not in allowed:
                errs.append(f"{cid}: {k}={c[k]!r} not in {sorted(map(str, allowed))}")
        if cid in ids:
            errs.append(f"{cid}: duplicate id")
        ids.add(cid)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(cid)):
            errs.append(f"{cid}: id must be kebab-case")
        if c.get("status") == "retired":
            r = c.get("retired") or {}
            if not r.get("reason") or not r.get("date"):
                errs.append(f"{cid}: retired claims need retired.date and retired.reason")
            if c.get("usage") != "never":
                errs.append(f"{cid}: retired claims must have usage=never")
        if as_date(c.get("verified")) is None:
            errs.append(f"{cid}: verified must be YYYY-MM-DD")
        if c.get("tier") == 3 and c.get("usage") == "resume":
            errs.append(f"{cid}: tier 3 claims cannot be resume usage")
    st = load_stories()
    for s in st.get("stories", []):
        sid = s.get("id", "?")
        for ref in s.get("claims", []):
            if ref not in ids:
                errs.append(f"story {sid}: unknown claim {ref}")
        if not s.get("title"):
            errs.append(f"story {sid}: needs a title")
        if s.get("status") not in STORY_STATUS:
            errs.append(f"story {sid}: status must be one of {sorted(STORY_STATUS)}")
        for k in ("situation", "task", "action", "result", "short"):
            if not s.get(k):
                warns.append(f"story {sid}: missing {k}")
    for w in stale_claims(90):
        warns.append(f"stale: {w}")
    n_active = sum(1 for c in led["claims"] if c.get("status") == "active")
    n_ret = sum(1 for c in led["claims"] if c.get("status") == "retired")
    n_need = sum(1 for c in led["claims"] if c.get("status") == "needed")
    for e in errs:
        print("ERROR", e)
    for w in warns:
        print("WARN ", w)
    print(f"LEDGER {'FAIL' if errs else 'OK'}: {n_active} active, {n_ret} retired, {n_need} needed, "
          f"{len(st.get('stories', []))} stories, {len(errs)} errors, {len(warns)} warnings")
    return 1 if errs else 0


def stale_claims(days: int) -> list[str]:
    led = load_ledger()
    today = dt.date.today()
    out = []
    for c in led["claims"]:
        if c.get("status") != "active":
            continue
        if "present" not in str(c.get("period", "")) and not str(c.get("period", "")).endswith(str(today.year)):
            continue
        v = as_date(c.get("verified"))
        if v and (today - v).days > days:
            out.append(f"{c['id']} (verified {v}, {(today - v).days} days)")
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    led = load_ledger()
    if cmd == "check":
        return check()
    if cmd == "gaps":
        for c in led["claims"]:
            if c.get("status") == "needed":
                print(f"{c['id']}: {c['statement']}")
        return 0
    if cmd == "stale":
        days = int(rest[1]) if len(rest) > 1 and rest[0] == "--days" else 90
        for s in stale_claims(days):
            print(s)
        return 0
    if cmd == "find":
        q = " ".join(rest).lower()
        for c in led["claims"]:
            hay = " ".join([c["id"], c.get("statement", ""), " ".join(c.get("tags", []) or [])]).lower()
            if q in hay:
                print(f"[{c['status']}/{c['usage']}] {c['id']}: {c['statement']}")
        return 0
    if cmd == "show":
        for c in led["claims"]:
            if c["id"] == rest[0]:
                import yaml
                print(yaml.safe_dump(c, sort_keys=False, allow_unicode=True))
                return 0
        print("not found")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
