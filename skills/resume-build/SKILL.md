---
name: resume-build
description: Build a resume tailored to one job from your approved career facts, then check that every number traces to a fact, nothing echoes the posting, and every must-have is covered. Use after a job fit check, or when someone says "build my resume for," "tailor my resume," or "make the application."
license: MIT
metadata:
  version: "0.1.0"
---

# Resume build

`<kit>` below means the kit's own folder: `${CLAUDE_PLUGIN_ROOT}` when that's set, otherwise the folder two levels above this SKILL.md. Run the scripts from the working folder, the one that holds `career/`.

Every line on the page cites the facts it rests on, and the checks fail if a number doesn't trace back.

## Before starting

Find the job's evaluation in `career/data/evaluations/`. If there isn't one, run `job-fit` first. If its verdict is Pass or Fails a must-have, say so and build only if they say to go ahead anyway.

## Steps

1. **Plan.** From the evaluation: which must-haves lead, the lead order for its `profile` in `career/rules/target-profiles.yaml`, where each `required_terms` noun can land in their own sentences, and which must-haves are gaps. A must-have gap means a short cover note that names it honestly.
2. **Write the spec** at `career/data/specs/<same name as the evaluation>.yaml`, in the shape of the kit's example (`<kit>/examples/alex/career/data/specs/example-target.yaml`). It starts with `target` (the name), `evaluation` and `posting` (their paths, as `career/data/...`), then the headline, a short first-person summary, three to six "how I work" lines, then each company with its bullets, newest first. Every line lists the fact ids it rests on in `claims`. Only active facts with `usage: resume`. If they use the AI OS starter, read `voice/core.md` first and write the way they sound.
3. **Build:** `python3 <kit>/career/engine/build.py career/data/specs/<name>.yaml --out career/out/<name>` from the working folder. It must print BUILD PASS. The PDF needs LibreOffice and `pip install pypdf`. Without them, add `--no-pdf` for the Word file and tell them how to get the PDF.
4. **Lint:** `python3 <kit>/career/engine/lint.py "<the resume file, PDF or Word>" --posting career/data/postings/<name>.md`. It must print LINT PASS. Fix and rebuild until it does.
5. **Coverage:** `python3 <kit>/career/engine/coverage.py career/data/specs/<name>.yaml`. It must print COVERAGE PASS. A `missing` row means a fact exists but the page doesn't cite it: fix the spec. A required term that isn't on the page gets a fix in their words, or stays off when it's a true gap.
6. **Look at it.** If page previews were written, read them: a block split across pages, an orphan line, crowding.
7. **Show them** where the file is (its path), what it covers, each must-have it doesn't cover named by the gap in the evaluation, and the cover note if there is one.

## When they mention something that isn't an approved fact

Don't stop to ask. Build the resume from the approved facts, with that number or claim left off the page and out of the spec. In the reply, say it was held back because it isn't an approved fact yet, and offer to add it through `set-up-my-career` (or by confirming it), then rebuild with it cited.

## Never

- A number, title, date or result that isn't in an approved fact.
- More ownership than the fact says. Contributed is not led.
- A sentence copied from the posting.
