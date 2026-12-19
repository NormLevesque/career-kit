#!/usr/bin/env python3
"""Requirement coverage: does the resume show the evidence the evaluation found?

Usage:
  python3 career/engine/coverage.py <spec.yaml> [--md out.md]

Reads the spec's evaluation (coverage list: req, type, rating, claims) and the claims the spec cites.
For every requirement:
  shown     an evidence claim for it is cited on the page
  missing   evidence exists in the ledger but the page does not cite it  -> ERROR for must-haves rated strong/partial
  gap       no usable evidence (rating gap, or evidence is interview-only) -> goes to the cover note or interview plan

Optional evaluation fields:
  required_terms  posting nouns a screener searches for; each is checked (case-insensitive, word boundary, simple
                  plural) against the spec's rendered text. Missing terms print "WARN required term not on page:
                  <term>", add a "Required terms" table to --md, and print "TERMS covered=N/M". Never affects exit code.
  profile         established | growth | mission (career/rules/target-profiles.yaml). Prints the lead-with line; a missing
                  profile warns; an unknown value is an ERROR.

Exit 1 on any ERROR. Last line: "COVERAGE PASS|FAIL shown=N missing=N gap=N cover_note=yes|no".
"""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from careerlib import ROOT, load_ledger, load_yaml, rules_file  # noqa: E402

REPO = ROOT.parent


def cited_claims(spec: dict) -> set[str]:
    out: set[str] = set()

    def walk(n):
        if isinstance(n, dict):
            out.update(n.get("claims", []) or [])
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(spec)
    return out


def rendered_text(spec: dict) -> str:
    """Every text field the resume renders: headline, summary, how I work, role titles, subline, intro, bullets, earlier."""
    parts: list[str] = [spec.get("headline", "")]

    def add(node):
        if isinstance(node, dict):
            parts.append(node.get("label", ""))
            parts.append(node.get("text", ""))

    for node in spec.get("summary", []) + spec.get("how_i_work", []):
        add(node)
    for blk in spec.get("experience", []):
        add(blk.get("subline"))
        add(blk.get("intro"))
        for node in blk.get("bullets", []) or []:
            add(node)
    add(spec.get("earlier"))
    roles = load_ledger().get("roles", [])
    for blk in spec.get("experience", []):
        if blk.get("titles", "auto") == "auto":      # same resolution as build.py: every ledger title for the company
            parts.extend(r["title"] for r in roles if r["company"] == blk["company"])
        else:
            parts.append(blk["titles"])
    return " ".join(p for p in parts if p)


def _squash(s: str) -> str:
    """Case-fold and drop hyphens so e-commerce, eCommerce and ecommerce compare equal."""
    return s.replace("-", "").replace("\u2011", "").lower()


def term_on_page(term: str, text: str) -> bool:
    """Case-insensitive, word-boundary match tolerating a simple plural (s, es, y -> ies)."""
    def spaced(s: str) -> str:
        return s.replace("-", " ").replace("‑", " ").lower()

    def hit(t: str, x: str) -> bool:
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]  # "KPIs" also matches "KPI", "insights" matches "insight"
        alts = [re.escape(t) + r"(?:s|es)?"]
        if t.endswith("y"):
            alts.append(re.escape(t[:-1]) + "ies")
        return re.search(r"\b(?:" + "|".join(alts) + r")\b", x, re.IGNORECASE) is not None

    # Hyphens as spaces keep "member-first" matching "member"; squashed keeps "e-commerce" matching "ecommerce".
    term = term.strip()
    return hit(spaced(term), spaced(text)) or hit(_squash(term), _squash(text))


def find_file(rel: str, spec_path: pathlib.Path) -> pathlib.Path:
    """A path written in a spec ("career/data/evaluations/x.yaml"), found from the person's career folder."""
    p = pathlib.Path(rel)
    tries = [REPO / p, ROOT / pathlib.Path(*p.parts[1:]) if p.parts and p.parts[0] == "career" else ROOT / p,
             spec_path.resolve().parent.parent / "evaluations" / p.name]
    for t in tries:
        if t.is_file():
            return t
    raise SystemExit(f"COVERAGE FAIL: can't find {rel}; check the evaluation line in the spec")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    spec_path = pathlib.Path(argv[0])
    md_out = pathlib.Path(argv[argv.index("--md") + 1]) if "--md" in argv else None
    spec = load_yaml(spec_path)
    ev = load_yaml(find_file(spec["evaluation"], spec_path))
    claims = {c["id"]: c for c in load_ledger()["claims"]}
    on_page = cited_claims(spec)

    rows, errors, n = [], 0, {"shown": 0, "missing": 0, "gap": 0}
    for r in ev.get("coverage", []):
        ev_claims = r.get("claims", []) or []
        paper = [c for c in ev_claims if claims.get(c, {}).get("usage") == "resume" and claims.get(c, {}).get("status") == "active"]
        shown = [c for c in paper if c in on_page]
        if r.get("evidence") == "education" and load_ledger().get("education"):
            state, action = "shown", "education section"
        elif r.get("rating") == "gap" or not paper:
            state, action = "gap", "cover note or interview"
        elif shown:
            state, action = "shown", ", ".join(shown)
        else:
            state, action = "missing", "cite one of: " + ", ".join(paper)
            if r.get("type") == "must":
                errors += 1
        n[state] += 1
        rows.append((r.get("type", ""), r.get("rating", ""), state, r["req"], action))

    profile_lines, bad_profile = [], False
    profiles = load_yaml(rules_file("target-profiles.yaml"))["profiles"]
    if ev.get("profile") is None:
        profile_lines.append(f"WARN evaluation has no profile ({'|'.join(profiles)}); set it in the job fit check")
    elif ev["profile"] not in profiles:
        profile_lines.append(f"ERROR unknown profile '{ev['profile']}' (allowed: {', '.join(profiles)})")
        bad_profile = True
    else:
        lead = profiles[ev["profile"]]["lead_proof"][:2]
        profile_lines.append(f"PROFILE {ev['profile']}: lead with {'; '.join(lead)}")
    errors += 1 if bad_profile else 0

    terms = ev.get("required_terms") or []
    page_text = rendered_text(spec)
    term_rows = [(t, term_on_page(t, page_text)) for t in terms]

    must_gaps = [x for x in rows if x[2] == "gap" and x[0] == "must"]
    cover = "yes" if must_gaps else "no"
    lines = ["| Type | Rating | State | Requirement | Evidence on page / action |", "|---|---|---|---|---|"]
    lines += [f"| {t} | {rt} | {st} | {rq} | {a} |" for t, rt, st, rq, a in rows]
    if must_gaps:
        lines += ["", "Must-have gaps (a gap means a cover note): " + "; ".join(x[3] for x in must_gaps)]
    if term_rows:
        lines += ["", "| Required term | On page |", "|---|---|"]
        lines += [f"| {t} | {'yes' if ok else 'no'} |" for t, ok in term_rows]
    table = "\n".join(lines)
    print(table)
    if md_out:
        md_out.write_text(table + "\n", encoding="utf-8")
    print("\n".join(profile_lines))
    for t, ok in term_rows:
        if not ok:
            print(f"WARN required term not on page: {t}")
    if term_rows:
        print(f"TERMS covered={sum(ok for _, ok in term_rows)}/{len(term_rows)}")
    print(f"COVERAGE {'FAIL' if errors else 'PASS'} shown={n['shown']} missing={n['missing']} gap={n['gap']} cover_note={cover}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
