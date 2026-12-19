#!/usr/bin/env python3
"""Checks the career kit's shape and voice. Run: python3 tests/test_kit.py. Last line: KIT PASS|FAIL."""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md", "AGENTS.md", "CLAUDE.md", "LICENSE", "LICENSE-docs.md", "NOTICE.md",
    ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json",
    "career/data/profile.yaml", "career/data/claims.yaml", "career/data/stories.yaml",
    "career/rules/resume-rules.yaml", "career/rules/target-profiles.yaml", "career/rules/question-bank.yaml",
    "career/templates/resume-shell.docx", "career/templates/prep-packet.md",
    "career/engine/careerlib.py", "career/engine/ledger.py", "career/engine/score.py", "career/engine/build.py",
    "career/engine/coverage.py", "career/engine/lint.py", "career/engine/prep.py", "career/engine/tests/test_engine.py",
    "CONTRIBUTING.md", "CHANGELOG.md", "scripts/release.sh", "evals/README.md",
    "docs/product.md", "docs/architecture.md",
]
# Phrases the voice rules ban in anything a reader sees (core rules 3 and 5, and the README format).
BANNED = [r"\bdelve", r"\blandscape\b", r"\bleverage", r"\bunlock", r"game-changer", r"\brobust\b", r"\bseamless",
          r"here's the thing", r"the real question is", r"\bnamed (risks|failure|issues)", r"in plain words",
          r"to be honest", r"first version", r"version one",
          r"plain files", r"jobs that report in", r"job contract"]
EXAMPLE_MARK = "made up"


def main() -> int:
    fails = []
    for f in REQUIRED:
        if not (ROOT / f).is_file():
            fails.append(f"missing {f}")
    for f in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
        try:
            json.loads((ROOT / f).read_text())
        except Exception as e:  # noqa: BLE001
            fails.append(f"{f} is not valid JSON: {e}")
    for sk in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = sk.read_text()
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if not m:
            fails.append(f"{sk.parent.name}: no frontmatter")
            continue
        fm = m.group(1)
        name = re.search(r"^name:\s*(\S+)", fm, re.M)
        if not name or name.group(1) != sk.parent.name:
            fails.append(f"{sk.parent.name}: name must match its folder")
        if not re.search(r"^description:\s*\S", fm, re.M):
            fails.append(f"{sk.parent.name}: needs a description")
    reader_files = [ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "CONTRIBUTING.md", ROOT / "docs/product.md", ROOT / "docs/architecture.md", *ROOT.glob("skills/*/SKILL.md"),
                    *ROOT.glob("career/rules/*.md"), *ROOT.glob("career/templates/*.md")]
    for p in reader_files:
        low = re.sub(r'"[^"\n]*"', '""', p.read_text().lower())  # a phrase quoted as an example is fine
        for b in BANNED:
            if re.search(b, low):
                fails.append(f"{p.relative_to(ROOT)}: banned phrase /{b}/")
    for p in [*(ROOT / "examples").rglob("*.md"), *(ROOT / "examples").rglob("*.yaml")]:
        if EXAMPLE_MARK not in p.read_text().lower():
            fails.append(f"{p.relative_to(ROOT)}: example files must say the person is made up")
    for case in sorted((ROOT / "evals").glob("*/*/case.yaml")):
        d = case.parent
        if not (ROOT / "skills" / d.parent.name / "SKILL.md").is_file():
            fails.append(f"eval {d.parent.name}/{d.name}: no skill named {d.parent.name}")
        for need in ("prompt.md", "fixtures.sh"):
            if not (d / need).is_file():
                fails.append(f"eval {d.parent.name}/{d.name}: missing {need}")
        graders = list((d / "graders").glob("*.md"))
        if not graders:
            fails.append(f"eval {d.parent.name}/{d.name}: no graders")
        for g in graders:
            if not re.match(r"---\ntype: (regex|llm|tool_used)\n", g.read_text()):
                fails.append(f"eval {d.parent.name}/{d.name}/{g.name}: unknown grader type")
    for sk in sorted((ROOT / "skills").glob("*/SKILL.md")):
        if not list((ROOT / "evals" / sk.parent.name).glob("*/case.yaml")):
            fails.append(f"skill {sk.parent.name} has no eval case")
    arch = ROOT / "docs" / "architecture.md"
    if arch.is_file():
        a = arch.read_text()
        for sk in sorted((ROOT / "skills").glob("*/SKILL.md")):
            if f"skills/{sk.parent.name}" not in a:
                fails.append(f"docs/architecture.md doesn't describe skill {sk.parent.name}")
        for case in sorted((ROOT / "evals").glob("*/*/case.yaml")):
            ref = f"{case.parent.parent.name}/{case.parent.name}"
            if ref not in a:
                fails.append(f"docs/architecture.md doesn't describe eval case {ref}")
    try:
        import yaml  # noqa: PLC0415
        if (yaml.safe_load((ROOT / "career/data/claims.yaml").read_text()) or {}).get("claims"):
            fails.append("career/data/claims.yaml must ship with no facts")
        if (yaml.safe_load((ROOT / "career/data/stories.yaml").read_text()) or {}).get("stories"):
            fails.append("career/data/stories.yaml must ship with no stories")
        if (yaml.safe_load((ROOT / "career/data/profile.yaml").read_text()) or {}).get("name"):
            fails.append("career/data/profile.yaml must ship blank")
    except ImportError:
        fails.append("PyYAML is needed: pip install pyyaml")
    for f in fails:
        print("FAIL", f)
    print(f"KIT {'FAIL' if fails else 'PASS'} checks={len(REQUIRED)}+skills+voice+examples")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
