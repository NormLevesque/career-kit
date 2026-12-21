#!/usr/bin/env bash
# Release the career kit from an up-to-date main. The version bump and changelog come in through a pull request like any change;
# this script runs the release gate (scripts/gate.py with gate.json: tests, privacy, then every eval case on pinned models),
# tags that version and publishes the GitHub release with the zip. It never commits to main.
# Usage: scripts/release.sh [--dry] [--deny PATH] [--publish-only]
#   --dry           run the free checks and the fixture preflight, say what the evals would run; tag and publish nothing
#   --publish-only  the tag is already pushed (its tree passed the gate); only build the zip and publish
# Last line: RELEASE OK <version> | RELEASE DRY OK ... | RELEASE FAIL <step>: <reason> | RELEASE INFRA <step>: <reason>
# RELEASE INFRA means a usage limit or sign-in problem: nothing to fix, rerun later; cases that passed are not rerun.
set -Eeuo pipefail
fail() { echo "RELEASE FAIL $1: $2"; exit 1; }
cd "$(git rev-parse --show-toplevel)"
DENY=""; ONLY=""; DRY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --deny) DENY="$2"; shift ;;
    --publish-only) ONLY=1 ;;
    --dry) DRY=1 ;;
    *) fail init "unknown argument: $1" ;;
  esac; shift
done
[ "$(git branch --show-current)" = "main" ] || fail init "release from main, after the pull request is merged"
[ -z "$(git status --porcelain)" ] || fail init "uncommitted changes; merge them through a pull request first"
command -v gh >/dev/null || fail init "the GitHub CLI (gh) is needed to publish the release"
git pull --quiet --ff-only || fail sync "could not fast-forward main"

if [ -z "$ONLY" ]; then   # --publish-only: the tag is already pushed, and its tree passed the gate
  GATE_ARGS="--tier public"; [ -z "$DRY" ] || GATE_ARGS="$GATE_ARGS --dry"
  set +e
  if [ -n "$DENY" ]; then GATE_OUT=$(python3 scripts/gate.py $GATE_ARGS --deny "$DENY"); else GATE_OUT=$(python3 scripts/gate.py $GATE_ARGS); fi
  RC=$?; set -e
  GATE_LINE=$(printf '%s\n' "$GATE_OUT" | tail -1)
  if [ "$RC" -eq 3 ]; then echo "RELEASE INFRA gate: ${GATE_LINE#GATE INFRA }"; exit 3; fi
  [ "$RC" -eq 0 ] || fail gate "${GATE_LINE#GATE FAIL }"
  echo "$GATE_LINE" >&2
fi

PJ=.claude-plugin/plugin.json
V=$(python3 -c "import json;print(json.load(open('$PJ'))['version'])")
[ -z "$DRY" ] || { echo "RELEASE DRY OK $V | ${GATE_LINE#GATE DRY OK } | nothing tagged or published"; exit 0; }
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
