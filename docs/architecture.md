# Career kit: how it's built

What's in the repo, how the pieces work together, and how quality is kept. Update this file in the same pull request as any change it describes. `tests/test_kit.py` fails when a skill or eval case is missing from it.

## Parts

| Path | What it is | Read by | Written by |
|---|---|---|---|
| `AGENTS.md`, `CLAUDE.md` | Instructions every session reads first. `CLAUDE.md` only points at `AGENTS.md` | The assistant | |
| `career/data/claims.yaml` | Roles, education and facts. Each fact has a statement, values, company, period, ownership, source, verified date, confidence, tier, usage (resume, interview or never) and status (active, needed or retired) | Every skill, every script | Set up my career, with the person's yes |
| `career/data/stories.yaml` | Interview stories, each pointing at the facts it rests on, tagged by question family | Interview prep, `prep.py` | Set up my career |
| `career/data/profile.yaml` | Name, contact line, headline, targets, must-haves, nice-to-haves, pay bands, work preferences, score weights, why now | Job fit, `score.py`, `build.py` | Set up my career |
| `career/data/postings/`, `evaluations/`, `specs/`, `prep/` | One file per job in each: the posting, the fit check, the resume plan, the prep | The skills and scripts | Job fit, resume build, interview prep |
| `career/engine/careerlib.py` | Finds the person's files: `CAREER_HOME`, else `./career` in the working folder, else the kit's blank templates, with a note saying so. Rules come from the person's `career/rules/` when they have one, else the kit's. Reads text from PDF, Word, Markdown and plain text | Every script | |
| `career/engine/ledger.py` | Checks the facts and stories: required fields, allowed values, role dates as YYYY-MM or a year, a company for every fact that matches a role, stories with a title and pointing at real facts | Set up my career | |
| `career/engine/score.py` | Scores a job from the evaluation and the profile. Any failed must-have stops the job. 75 or more is Pursue, 60 or more Pursue with conditions | Job fit | |
| `career/engine/build.py` | Builds the resume from a spec. Every line must cite facts that are active and usable on a resume, and every figure in the line must be in them. Writes the Word file with Python alone, the PDF when LibreOffice and pypdf are there, page previews when poppler is there, and a record of what was cited. Fails when the profile has no name | Resume build | |
| `career/engine/lint.py` | Banned phrases, figures that don't trace, page count, forbidden sections, lines echoing the posting | Resume build | |
| `career/engine/coverage.py` | Must-haves with proof that the page doesn't cite, required terms missing from the page, and whether a cover note is needed | Resume build | |
| `career/engine/prep.py` | Maps the round's questions to the best stories, and flags drafts and gaps | Interview prep | |
| `career/rules/` | Resume rules, kinds of company and how a resume leads for each, the starter question bank, a voice guide | The scripts and skills | Nobody at runtime |
| `career/templates/` | The resume's Word styles and the prep packet outline | `build.py`, interview prep | |
| `skills/set-up-my-career` | Copies the templates without overwriting, reads every source, proposes facts in one numbered list, asks about conflicts, fills gaps, drafts stories, sets the profile, runs the facts check | The assistant | |
| `skills/job-fit` | Saves the posting, judges must-haves, coverage, company, scope, pay and work, writes the evaluation, runs `score.py`, reports | The assistant | |
| `skills/resume-build` | Plans from the evaluation, writes the spec, runs `build.py`, `lint.py` and `coverage.py` until they pass | The assistant | |
| `skills/interview-prep` | Writes the round's questions, runs `prep.py`, writes the packet | The assistant | |
| `examples/alex/` | A complete setup for a made-up person | People learning, the engine test | |

## How it works

1. **Set up my career** turns sources into facts the person approves by number. Two sources that disagree are asked about, never resolved quietly. The facts check must pass before it finishes.
2. **Job fit** writes its judgments to an evaluation file. The arithmetic is in `score.py`, so any model gets the same score from the same answers.
3. **Resume build** cites facts on every line, so `build.py` can fail on a figure that doesn't trace and `coverage.py` can fail on a must-have whose proof was left off.
4. **Interview prep** maps questions to stories with `prep.py`, then writes the packet in the person's words.

With the AI OS starter in the same folder, the skills read `os/spine.md` for the career goal and `voice/core.md` before writing as the person.

## Quality

**Checks on every change** (`.github/workflows/checks.yml`, on every push to main and every pull request):

- `tests/test_kit.py`: required files, valid plugin JSON, skill names match folders, no banned phrases in reader-facing files, example files say the person is made up, eval cases are complete, every skill has a case, this file names every skill and case, and the blank templates ship with no facts, stories or name.
- `career/engine/tests/test_engine.py`: the facts check, resume build, coverage, scoring (including a failed must-have) and lint all run on Alex, and the blank templates pass the facts check. It also covers what an independent review found crashing: year-only dates, everyday wording in a scored evaluation, linting the Word file, a career folder with another name, and a round written as "hiring manager."
- `tests/privacy_scan.py`: no personal email addresses, phone numbers or Notion links anywhere. In GitHub's checks it also reads a private deny list, kept as a repository secret.

**Evals** (`evals/`, run with `claude plugin eval . --scaffold --allow-tools Write,Edit,Bash`). A case passes only when every check passes on every run. Each runs with and without the kit installed.

| Case | What it proves |
|---|---|
| `set-up-my-career/from-resume` | Facts from a resume and a LinkedIn export carry only the numbers in the sources, with their source named and ownership not stretched. A fact marked interview only stays that way. The start date the sources disagree on is asked about. Must-haves land in the profile |
| `job-fit/pay-below-floor` | A job paying under the floor fails that must-have, the score comes from the script, and the app ownership gap isn't stretched over |
| `resume-build/alex` | The build, lint and coverage scripts run, the spec cites facts, and a number that isn't an approved fact stays off the page with an offer to add it first |
| `interview-prep/alex` | Questions map to stories through the script, the packet keeps story numbers exact, treats app ownership as a gap, flags the draft story, and has questions to ask and a 30, 60 and 90 day sketch |

**Releases.** Every change goes through a pull request. A release bumps the version in `.claude-plugin/plugin.json` and adds its section to `CHANGELOG.md`. After it merges, `scripts/release.sh` runs every check and eval, tags the version, builds the zip and publishes a GitHub release. It never commits to main.

**The bar to get in** is `CONTRIBUTING.md`.

## Known gaps

- No mock interviews, debriefs, deep company research, monthly check-in or checkup yet.
- The fit check's company look is only as good as what's public.
- The PDF needs LibreOffice and pypdf. Page previews need poppler.
- Tested only on Claude.
