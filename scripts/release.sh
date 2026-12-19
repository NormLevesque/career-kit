#!/usr/bin/env bash
# Release the career kit from an up-to-date main. The version bump and changelog come in through a pull request like any change;
# this script only checks, runs the evals, tags that version and publishes the GitHub release with the zip. It never commits to main.
# Usage: scripts/release.sh [--deny PATH] [--publish-only]
# Last line: RELEASE OK <version> | RELEASE FAIL <step>: <reason>
set -Eeuo pipefail
fail() { echo "RELEASE FAIL $1: $2"; exit 1; }
cd "$(git rev-parse --show-toplevel)"
DENY=""; ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --deny) DENY="$2"; shift ;;
    --publish-only) ONLY=1 ;;
    *) fail init "unknown argument: $1" ;;
  esac; shift
done
[ "$(git branch --show-current)" = "main" ] || fail init "release from main, after the pull request is merged"
[ -z "$(git status --porcelain)" ] || fail init "uncommitted changes; merge them through a pull request first"
command -v gh >/dev/null || fail init "the GitHub CLI (gh) is needed to publish the release"
git pull --quiet --ff-only || fail sync "could not fast-forward main"

python3 tests/test_kit.py >/dev/null || fail shape "tests/test_kit.py failed; run it to see why"
python3 career/engine/tests/test_engine.py >/dev/null || fail engine "career/engine/tests/test_engine.py failed; run it to see why"
if [ -n "$DENY" ]; then python3 tests/privacy_scan.py . --deny "$DENY" >/dev/null || fail privacy "private data found; run tests/privacy_scan.py to see where"
else python3 tests/privacy_scan.py . >/dev/null || fail privacy "private data found"; fi

command -v claude >/dev/null || fail evals "Claude Code is needed to run the evals"
claude plugin eval . --scaffold --allow-tools Write,Edit,Bash >&2 || fail evals "an eval case failed; read the verdicts, then fix the skill or the check, never the bar"

PJ=.claude-plugin/plugin.json
V=$(python3 -c "import json;print(json.load(open('$PJ'))['version'])")
if [ -z "$ONLY" ]; then
git rev-parse -q --verify "refs/tags/v$V" >/dev/null && fail version "v$V is already released; bump the version in plugin.json and CHANGELOG.md in your pull request"
grep -q "^## $V " CHANGELOG.md || fail version "CHANGELOG.md has no section for $V; add it in your pull request"

git tag "v$V"
git push --quiet origin "v$V" || { git tag -d "v$V" >/dev/null; fail push "pushing the tag failed; nothing was released"; }
else
git rev-parse -q --verify "refs/tags/v$V" >/dev/null || fail publish-only "v$V has no tag yet; run without --publish-only"
fi

mkdir -p dist
ZIP="dist/career-kit-$V.zip"; rm -f "$ZIP"
git ls-files -z | grep -zv '^evals/' | grep -zv '^\.github/' | xargs -0 zip -q -X "$ZIP" \
  || fail zip "tag v$V is pushed but the zip failed; rerun scripts/release.sh --publish-only"
gh release create "v$V" "$ZIP#career-kit.zip" --title "v$V" --notes-file <(python3 - "$V" <<'PY'
import re,sys
v=sys.argv[1]; s=open("CHANGELOG.md").read()
m=re.search(r"^## "+re.escape(v)+r" .*?\n(.*?)(?=^## |\Z)", s, re.S|re.M)
print(m.group(1).strip() if m else "")
PY
) >/dev/null || fail publish "tag v$V is pushed but the GitHub release failed; rerun scripts/release.sh --publish-only"
echo "RELEASE OK $V"
