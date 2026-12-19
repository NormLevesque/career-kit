#!/usr/bin/env python3
"""Runs the engine end to end on Alex, the made-up example, and loads the blank templates.
Run: python3 career/engine/tests/test_engine.py. Last line: ENGINE TESTS PASS|FAIL."""
from __future__ import annotations

import contextlib
import io
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
KIT = HERE.parents[1]                          # career/
REPO = KIT.parent
os.environ["CAREER_HOME"] = str(REPO / "examples" / "alex" / "career")
sys.path.insert(0, str(HERE.parent))
import build  # noqa: E402
import coverage  # noqa: E402
import ledger  # noqa: E402
import lint  # noqa: E402
import score  # noqa: E402
from careerlib import DATA, load_ledger, load_rules, load_yaml  # noqa: E402


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*a, **k)
    return rc, buf.getvalue()


def main() -> int:
    fails = []
    if quiet(ledger.check)[0] != 0:
        fails.append("ledger check on Alex")
    spec = DATA / "specs" / "example-target.yaml"
    with tempfile.TemporaryDirectory() as td:
        rc, out = quiet(build.build, spec, pathlib.Path(td), make_pdf=False)
        if rc != 0:
            fails.append("build:\n" + out)
    rc, out = quiet(coverage.main, [str(spec)])
    if rc != 0 or "COVERAGE PASS" not in out:
        fails.append("coverage:\n" + out)
    res = score.evaluate(load_yaml(DATA / "evaluations" / "example-target.yaml"), load_yaml(DATA / "profile.yaml"))
    if res["verdict"] != "Pursue" or res["total"] != 84:
        fails.append(f"score: expected Pursue 84, got {res['verdict']} {res['total']}")
    failing = load_yaml(DATA / "evaluations" / "example-target.yaml")
    failing["must_haves"]["pay-floor"] = "Fail"
    if score.evaluate(failing, load_yaml(DATA / "profile.yaml"))["verdict"] != "Fails a must-have":
        fails.append("score: a failed must-have didn't stop the job")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("Alex Rivera\nHarborline   2020 - Present\n- Growth: Grew revenue $90M as a results-driven leader.\n")
    e, w, rep = lint.lint_file(pathlib.Path(fh.name), load_rules(), load_ledger(), None)
    joined = "\n".join(rep).lower()
    for x in ("$90m", "results-driven"):
        if x not in joined:
            fails.append(f"lint did not flag {x}")
    # Found in review, Dec 14, 2026: each of these crashed.
    if build.ym("2021") != "2021" or build.ym("2021-03") != "Mar 2021":
        fails.append("build: dates as a year or YYYY-MM")
    loose = load_yaml(DATA / "evaluations" / "example-target.yaml")
    loose.update(scope="Step down", culture="Mixed")
    loose["org"]["grade"] = "B+"
    loose["coverage"][0]["rating"] = "Strong"
    try:
        score.evaluate(loose, load_yaml(DATA / "profile.yaml"))
    except BaseException as e:  # noqa: BLE001
        fails.append(f"score: everyday wording crashed it ({e})")
    with tempfile.TemporaryDirectory() as td:
        rc, out = quiet(build.build, spec, pathlib.Path(td), make_pdf=False)
        docx = next(pathlib.Path(td).glob("*.docx"), None)
        if not docx:
            fails.append("build: no Word file")
        else:
            e2, w2, rep2 = lint.lint_file(docx, load_rules(), load_ledger(), None)
            if "Harborline" not in lint.extract_text(docx)[0]:
                fails.append("lint can't read the Word file")
    with tempfile.TemporaryDirectory() as td:
        other = pathlib.Path(td) / "my-job-search"
        import shutil
        shutil.copytree(REPO / "examples" / "alex" / "career", other)
        r = subprocess.run([sys.executable, str(HERE.parent / "coverage.py"), str(other / "data/specs/example-target.yaml")],
                           capture_output=True, text=True, env={**os.environ, "CAREER_HOME": str(other)}, cwd=td)
        if "COVERAGE PASS" not in r.stdout:
            fails.append("coverage with a career folder of another name:\n" + r.stdout + r.stderr)
        prep_file = other / "data" / "prep" / "t.yaml"
        prep_file.parent.mkdir(exist_ok=True)
        prep_file.write_text("target: example-target\nround: hiring manager\ninclude_bank: true\n")
        r = subprocess.run([sys.executable, str(HERE.parent / "prep.py"), str(prep_file)], capture_output=True, text=True,
                           env={**os.environ, "CAREER_HOME": str(other)})
        if "PREP OK" not in r.stdout or "questions=0" in r.stdout:
            fails.append("prep with round 'hiring manager':\n" + r.stdout + r.stderr)
    blank = subprocess.run([sys.executable, str(HERE.parent / "ledger.py"), "check"], capture_output=True, text=True,
                           env={**os.environ, "CAREER_HOME": str(KIT)})
    if blank.returncode != 0:
        fails.append("blank templates fail the ledger check:\n" + blank.stdout + blank.stderr)
    for f in fails:
        print("FAIL", f)
    print(f"ENGINE TESTS {'FAIL' if fails else 'PASS'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
