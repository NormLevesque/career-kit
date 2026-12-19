#!/usr/bin/env python3
"""Map interview questions to stories. The arithmetic part of interview prep.

Usage:
  python3 career/engine/prep.py <prep.yaml> [--md out.md]

prep.yaml (written by the interview-prep skill):
  target: <target id>
  round: recruiter | hiring-manager | peer | executive | panel | readiness
  include_bank: true            # add career/rules/question-bank.yaml questions for this round
  questions:                    # role- and company-specific additions
    - {q: "...", families: [loyalty, customer-research], source: "posting" | "expected" | "<url>"}

For every question: best stories by family overlap (status != retired), with flags:
  DRAFT   story not yet reviewed in the candidate's own voice   TIER3  rests on tier-3 claims: spoken only, careful
  GAP     no story covers it: prepare a bridge answer
Last line: "PREP OK questions=N covered=N gaps=N".
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from careerlib import load_ledger, load_stories, load_yaml, rules_file  # noqa: E402


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    spec = load_yaml(pathlib.Path(argv[0]))
    md_out = pathlib.Path(argv[argv.index("--md") + 1]) if "--md" in argv else None
    rnd = str(spec.get("round", "readiness")).strip().lower().replace(" ", "-")
    known = {"readiness", "recruiter", "hiring-manager", "peer", "executive", "panel"}
    if rnd not in known:
        print(f"PREP FAIL: round '{spec.get('round')}' isn't one of {', '.join(sorted(known))}")
        return 1
    qs = []
    if spec.get("include_bank", True):
        bank = load_yaml(rules_file("question-bank.yaml"))["questions"]
        for b in bank:
            if rnd in ("readiness", "panel") or rnd in b.get("round", []):
                qs.append({"q": b["q"], "families": b.get("families", []), "source": "bank", "note": b.get("note", "")})
    qs += spec.get("questions", []) or []

    stories = [s for s in load_stories()["stories"] if s.get("status") != "retired"]
    claims = {c["id"]: c for c in load_ledger()["claims"]}
    rows, covered, gaps = [], 0, 0
    for q in qs:
        fam = set(q.get("families", []))
        if not fam:
            rows.append((q["q"], q.get("source", ""), "—", q.get("note", "") or "answer from what you know about the company"))
            continue
        scored = sorted(((len(fam & set(s.get("answers", []))), s) for s in stories), key=lambda t: -t[0])
        best = [s for n, s in scored if n > 0][:2]
        if not best:
            gaps += 1
            rows.append((q["q"], q.get("source", ""), "GAP", "no story covers " + ", ".join(sorted(fam)) + ": prepare a bridge answer"))
            continue
        covered += 1
        cells = []
        for s in best:
            flags = []
            if s.get("status") == "draft":
                flags.append("DRAFT")
            if any(claims.get(c, {}).get("tier") == 3 for c in s.get("claims", [])) or s.get("tier") == 3:
                flags.append("TIER3")
            cells.append(f"{s['id']} ({s.get('title', s['id'])})" + (f" [{' '.join(flags)}]" if flags else ""))
        rows.append((q["q"], q.get("source", ""), "; ".join(cells), ""))

    lines = ["| Question | Source | Stories | Note |", "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    table = "\n".join(lines)
    print(table)
    if md_out:
        md_out.write_text(table + "\n", encoding="utf-8")
    print(f"PREP OK questions={len(rows)} covered={covered} gaps={gaps}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
