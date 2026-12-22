---
name: set-up-my-career
description: Build your career profile from what you already have (resumes, a LinkedIn export, performance reviews, notes), then fill the gaps, draft your interview stories and set your must-haves. Use when someone says "set up my career," "build my career profile," "start my job search," or the job fit check finds no profile, or to add new facts later.
license: MIT
metadata:
  version: "0.1.0"
---

# Set up my career

`<kit>` below means the kit's own folder: `${CLAUDE_PLUGIN_ROOT}` when that's set, otherwise the folder two levels above this SKILL.md. Run the scripts from the working folder, the one that holds `career/`.

Turns what someone already has into three files the rest of the kit runs on: their facts, their stories and their profile. About 30 minutes. One question per message. Nothing goes in without their approval.

## First: look before writing anything

1. Check the working folder for `career/data/claims.yaml`. If it already holds facts, this run **adds**: new facts go through the same yes as below, and nothing of theirs is changed or removed without its own yes.
2. If there's no `career/` folder, copy these from `<kit>/career/data/` into `career/data/` with your file tools, skipping any that exist: `profile.yaml`, `claims.yaml`, `stories.yaml`, and the empty `postings/`, `evaluations/`, `specs/` and `prep/` folders.
3. If they use the AI OS starter (`os/spine.md` and `voice/core.md` exist), read both. Take their career goal from the Spine instead of asking again, and write every draft in their voice.
4. Tell them once, in a line, that `career/` holds personal information: keep it out of any public repo.

## Steps

1. **Gather.** Ask for everything at once: "Attach or paste whatever you have: resumes (old ones too), your LinkedIn export, performance reviews, award notes, anything you keep about your wins." Say how to get the LinkedIn export (Settings, Data privacy, Get a copy of your data; the Profile and Positions files are enough). Having nothing is fine: go to step 4 and build from their answers.
2. **Read every source in full.** Build `roles` (company, title, start, end, location, source) and `education` (degree, school, source). Every role and education entry names its `source` document, like every fact. Dates are `YYYY-MM` when a source gives the month, `YYYY` when it gives only the year (never add a month), and `end` can be `present`. When two sources disagree on a date, write the role with the date you think is right and ask in step 3; the role must exist for its facts to pass the check. Then pull out every fact a resume or interview could use: scope (people, budget, customers), results with numbers, launches, awards, feedback themes. For each, write a claim:
   - `company`: exactly as it appears in `roles`, or `General` for something not tied to one job, or `Education`.
   - `period`: the year or years it happened (`2023`, `2021-2023`, `2022-present`).
   - `statement` in first person, in their words where a source has them.
   - `values`: every number in the statement, exactly as the source has it.
   - `ownership`: what the source supports. Owned, led, co-led, partnered, authored or contributed. When a source is unclear, pick the smaller one and ask.
   - `source`: which document and where in it. `verified`: today. `confidence`: high when a document states it, medium when only they said it.
   - `tier`: 1 for a fact they'd say anywhere, 2 for one from inside a company they'd share only in conversation, 3 for one that should never leave their files. `status` active, `usage` from their answer in step 3 (a tier 3 fact is always `never`).
   Id: the company in lowercase, a dash, then two or three words (`acme-checkout-rebuild`).
3. **Show one numbered list,** grouped by company, newest first. Each line: the fact, and your pick for where it can go (resume, or interview only when it's private, unverified or sensitive). Then two things from the sources that don't agree, if any, each with both versions and where each came from. Ask them to answer by number ("all yes, 4 interview only, 7 no"). Write only what they approved. A conflict waits for their answer; never pick one quietly.
4. **Fill the gaps,** one question at a time, five at most, any of them skippable:
   - For their three strongest facts with no number: "How much, how many, or compared to what?"
   - Their scope now: how many people, what budget or what they're responsible for.
   - If they had no documents: their roles, then their proudest result in each.
   A number they think exists but can't find goes in as `status: needed` with a note on where to look. Never guess one.
5. **Draft stories.** Pick the three to five strongest facts and draft a story for each: situation, task, action, result, and a 60-second `short` version, with an `id` (`s-` and a word or two), a `title`, `status`, `claims` pointing at the facts it rests on and `answers` tags from the question families in `<kit>/career/rules/question-bank.yaml`. Every story is `status: draft`. Show them; a story becomes `reviewed` only when they've said it back in their own words.
6. **Set what they're looking for,** one question at a time:
   - Roles and level they'd take, and the kind of company (established, growth or mission; show what each means from `career/rules/target-profiles.yaml`).
   - Must-haves: anything that rules a job out. Pay floor only if they want it in; pay can stay out of the files entirely.
   - How they want to work: commute limit, office days, remote.
   - Nice-to-haves, and why they're looking now, in their words.
   - The score weights: show the defaults in one line and ask only if they'd change them.
7. **Write the profile:** `career/data/profile.yaml`, with their name, the contact line they want on a resume and a one-line headline in their words.
8. **Check.** Run `python3 <kit>/career/engine/ledger.py check` from the working folder. It must print LEDGER OK. Fix what it reports and run it again.
9. **Report** in under 120 words: how many facts, stories and open gaps, and one next action: "Share a job posting and say 'check this job.'"

## Rules for this skill

- Never invent a fact, number, title, date or employer. Not knowing is an answer.
- A number on a resume must be a number in a fact they approved.
- Their words over yours. Don't polish what they said into copy.
- Nothing about other people beyond their role: no names of reports, clients or coworkers in a fact marked for a resume.
- Never delete a fact. A wrong one is retired: `status: retired`, `usage: never`, and a `retired: {date, reason}` line.
