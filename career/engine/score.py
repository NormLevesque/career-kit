#!/usr/bin/env python3
"""Score a job against your own profile. Arithmetic only, so the same answers always give the same score.

Usage: python3 career/engine/score.py career/data/evaluations/<slug>.yaml [--json]

The evaluation file holds the judgments the job fit check makes (how well your facts cover each requirement,
scope, how the company looks, pay, where and how you'd work, culture, and a Pass or Fail for each must-have).
Your weights, pay bands and must-haves come from career/data/profile.yaml.
Last line: "VERDICT <Pursue|Pursue with conditions|Pass|Fails a must-have> | score N".
"""
from __future__ import annotations

import json
import pathlib
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from careerlib import DATA, load_yaml  # noqa: E402

RATING = {"strong": 1.0, "partial": 0.5, "gap": 0.0}
WEIGHT = {"must": 2, "pref": 1}
SCOPE = {"bigger": 90, "same": 80, "narrower": 60, "step-down": 40}
GRADE = {"A": 90, "B": 75, "C": 55, "D": 35}
CULTURE = {"strong": 85, "mixed": 60, "weak": 35, "unknown": 50}
DEFAULT_WEIGHTS = {"fit": 30, "scope": 20, "org": 15, "pay": 15, "work": 10, "culture": 10}


def _pick(table: dict, value, what: str, fix=lambda v: str(v).strip().lower()):
    key = fix(value)
    if key not in table:
        raise SystemExit(f"SCORE FAIL: {what} '{value}' isn't one of {', '.join(table)}")
    return table[key]


def fit_score(cov: list[dict]) -> tuple[int, str]:
    num = sum(_pick(WEIGHT, c["type"], "type") * _pick(RATING, c["rating"], "rating") for c in cov)
    den = sum(_pick(WEIGHT, c["type"], "type") for c in cov) or 1
    return round(100 * num / den), f"{num:g} of {den} weighted"


def org_score(o: dict) -> tuple[int, str]:
    s = _pick(GRADE, o["grade"], "company grade", lambda v: str(v).strip().upper().rstrip("+-"))
    parts = [f"grade {o['grade']}"]
    adj = o.get("adjustments") or {}
    if not isinstance(adj, dict):
        raise SystemExit("SCORE FAIL: org adjustments must look like {reason: points}, for example {layoffs: -5}")
    for k, v in adj.items():
        s += v
        parts.append(f"{k} {v:+d}")
    return max(0, min(100, s)), ", ".join(parts)


def pay_score(p: dict, bands: dict) -> tuple[int, str]:
    if p.get("low") is None or p.get("high") is None:
        return 50, "pay not stated"
    m = (p["low"] + p["high"]) / 2
    if not bands:
        return 50, f"midpoint {m:,.0f}, no pay bands in your profile"
    s = 100 if m >= bands.get("great", float("inf")) else 85 if m >= bands.get("good", float("inf")) else 70 if m >= bands.get("floor", 0) else 40
    return s, f"midpoint {m:,.0f}"


def work_score(w: dict, prefs: dict) -> tuple[int, str]:
    if w.get("remote"):
        return 100, "remote"
    s, parts = 80, []
    limit = prefs.get("max_commute_minutes")
    if limit is not None and w.get("commute_minutes") is not None:
        ok = w["commute_minutes"] <= limit
        s = 80 if ok else 50
        parts.append(f"commute {w['commute_minutes']} min ({'within' if ok else 'over'} your {limit})")
    days = prefs.get("max_office_days")
    if days is not None and w.get("office_days") is not None:
        ok = w["office_days"] <= days
        s += 10 if ok else -20
        parts.append(f"{w['office_days']} office days ({'within' if ok else 'over'} your {days})")
    return max(0, min(100, s)), "; ".join(parts) or "no work preferences set"


def evaluate(doc: dict, profile: dict) -> dict:
    weights = profile.get("weights") or DEFAULT_WEIGHTS
    fit, fit_b = fit_score(doc["coverage"])
    org, org_b = org_score(doc["org"])
    pay, pay_b = pay_score(doc.get("pay") or {}, profile.get("pay") or {})
    work, work_b = work_score(doc.get("work") or {}, profile.get("work") or {})
    scope = _pick(SCOPE, doc["scope"], "scope", lambda v: str(v).strip().lower().replace(" ", "-"))
    culture = _pick(CULTURE, doc.get("culture") or "unknown", "culture")
    scores = {"fit": fit, "scope": scope, "org": org, "pay": pay, "work": work, "culture": culture}
    total = round(sum(weights.get(k, 0) * v for k, v in scores.items()) / (sum(weights.values()) or 1))
    must = {m["id"] for m in profile.get("must_haves", [])}
    gates = doc.get("must_haves") or {}
    answers = {k: str(v).strip().capitalize() for k, v in gates.items()}
    failed = sorted(k for k, v in answers.items() if v == "Fail")
    unknown = sorted(k for k in must if answers.get(k, "Unknown") == "Unknown")
    if failed:
        verdict = "Fails a must-have"
    else:
        verdict = "Pursue" if total >= 75 else "Pursue with conditions" if total >= 60 else "Pass"
    return {
        "scores": scores, "total": total, "verdict": verdict, "failed_must_haves": failed,
        "unknown_must_haves": unknown,
        "basis": {"fit": fit_b, "org": org_b, "pay": pay_b, "work": work_b, "scope": doc["scope"],
                  "culture": doc.get("culture", "unknown")},
        "arithmetic": " + ".join(f"{weights.get(k, 0)}×{v}" for k, v in scores.items()) + f", divided by {sum(weights.values())}, = {total}",
    }


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    doc = yaml.safe_load(pathlib.Path(argv[0]).read_text(encoding="utf-8"))
    res = evaluate(doc, load_yaml(DATA / "profile.yaml") or {})
    if "--json" in argv:
        print(json.dumps(res, indent=2))
        return 0
    print(f"{doc['company']}: {doc['role']}")
    for k, v in res["scores"].items():
        print(f"  {k:8} {v:3}  ({res['basis'][k]})")
    print(f"  total    {res['total']:3}  ({res['arithmetic']})")
    if res["failed_must_haves"]:
        print("  fails must-have: " + ", ".join(res["failed_must_haves"]))
    if res["unknown_must_haves"]:
        print("  must-have not known yet: " + ", ".join(res["unknown_must_haves"]))
    print(f"VERDICT {res['verdict']} | score {res['total']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
