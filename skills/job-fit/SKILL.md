---
name: job-fit
description: Check one job against your career profile and facts. Gives a verdict and a score you can reproduce, how well your facts cover each requirement, what's unknown, and what to ask the recruiter. Use when someone shares a job posting or link and asks "check this job," "is this a fit," or "should I apply."
license: MIT
metadata:
  version: "0.1.0"
---

# Job fit check

`<kit>` below means the kit's own folder: `${CLAUDE_PLUGIN_ROOT}` when that's set, otherwise the folder two levels above this SKILL.md. Run the scripts from the working folder, the one that holds `career/`.

One job in, one decision out. The judgments are yours to make carefully; the arithmetic is the script's.

## Before starting

If the working folder has no `career/data/profile.yaml` with their targets, or `career/data/claims.yaml` has no facts, say the check needs their profile first and offer to run `set-up-my-career`. Stop.

## Steps

1. **Save the posting** to `career/data/postings/<YYYY-MM>-<company>-<role>.md`, or to the exact name they give you for the job's files (their name wins, with no date added): a short header (company, role, url, the date retrieved, and how: copied from the company's page, another site, or pasted), then the posting text. If you can't get the text, ask them to paste it and stop.
2. **Must-haves.** For each must-have in their profile, decide Pass, Fail or Unknown from the posting and what you find. Give the reason in one line. Unknown is a real answer and becomes a question for the recruiter.
3. **Coverage.** List the posting's requirements, each marked `must` or `pref`. For each, cite the fact ids that prove it and rate it:
   - `strong`: an active fact usable on a resume proves it.
   - `partial`: a fact comes close, or only an interview-only fact proves it.
   - `gap`: nothing does.
   Also set `profile` (established, growth or mission, from `career/rules/target-profiles.yaml`) and `required_terms`: 8 to 12 nouns a screener would search for (tools, domains, kinds of work). Nouns only.
4. **The company.** From the company's own site and recent news: size and direction, layoffs or hiring, who the role reports to, how they work in practice. Grade it A to D, with small adjustments for anything that clearly raises or lowers it. Every fact gets its source link. Then rate culture (`strong`, `mixed`, `weak` or `unknown`) against their nice-to-haves.
5. **Scope:** compared with their current role from `roles`, is this `bigger`, `same`, `narrower` or a `step-down`?
6. **Pay and work:** the posted pay range (`low`, `high`), or leave pay out when it isn't posted. Never guess pay. Remote, commute minutes from their location, office days.
7. **Score.** Write all of it to `career/data/evaluations/<same name as the posting>.yaml` in the shape of the kit's example (`<kit>/examples/alex/career/data/evaluations/example-target.yaml`): `company`, `role`, `evaluated`, `posting`, `profile`, `required_terms`, `coverage`, `scope`, `org` (`grade` A to D, and `adjustments` as `{reason: points}`), `pay` (`low`, `high`), `work` (`remote`, `commute_minutes`, `office_days`), `culture`, `must_haves` (each id from their profile: Pass, Fail or Unknown), `company_notes` (each fact with its `source` link) and `recruiter_questions`. Run `python3 <kit>/career/engine/score.py <that file>` from the working folder. Never work out the score yourself.
8. **Report** in under 150 words, counting the file paths and the recruiter questions (three at most); count before you send it. Open with the verdict and score, and for Fails a must-have, name which of their must-haves failed and why in that same line ("Fails a must-have: pay is under your 220,000 floor"). Must-haves are only theirs, from their profile; call what the posting asks for a requirement, never a must-have. Then the one or two things that decide it, the biggest gap, and the questions for the recruiter. Say whether a tailored resume is the next step: yes for Pursue or Pursue with conditions; for anything else, only if they say so.

## Guards

- One job per run.
- Never invent a requirement, company fact or pay figure.
- Never apply, contact anyone, or submit anything.
- If a requirement is a gap, say so plainly. Don't stretch a fact to cover it.
