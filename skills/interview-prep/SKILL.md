---
name: interview-prep
description: Build a prep packet for one interview round: the one-minute version of you for this job, the questions you're likely to get mapped to your stories, honest answers for the gaps, and questions to ask. Use when someone says they have an interview, a recruiter call is booked, or "prep me for."
license: MIT
metadata:
  version: "0.1.0"
---

# Interview prep

`<kit>` below means the kit's own folder: `${CLAUDE_PLUGIN_ROOT}` when that's set, otherwise the folder two levels above this SKILL.md. Run the scripts from the working folder, the one that holds `career/`.

## Before starting

If they've said not to ask, don't: use what they gave and what's in `career/data/`, and go straight to the steps. If the round's date looks past, still build the packet they asked for and mention the date in one line; they may be prepping for a moved or repeat round. Otherwise ask, one at a time and only what you don't know: the company and role, the round (one of `recruiter`, `hiring-manager`, `peer`, `executive`, `panel`, or `readiness` for before anything is booked), the date, and who they're meeting if they know. Find the job's evaluation and posting in `career/data/`. With no evaluation, run `job-fit` first.

## Steps

In the file names below, `<name>` is the job's evaluation file name without `.yaml`, and `<round>` is the round as written above.

1. **Map questions to stories.** Write `career/data/prep/<name>-<round>.yaml`: `target`, `round`, `include_bank: true`, and `questions` drawn from the posting and the evaluation's gaps, each with `families` tags and a `source` (`posting`, or `expected` when it's a standard question for the round). Run `python3 <kit>/career/engine/prep.py career/data/prep/<name>-<round>.yaml` from the working folder. It must end with PREP OK.
2. **Write the packet** right after PREP OK, at `career/data/prep/<name>-<round>.md` from the kit's `career/templates/prep-packet.md`. Don't stop to report the coverage or ask about gaps first; the gaps go in the packet:
   - The one-minute version: why this role, why now, in their words from `profile.yaml`, and the three things the interviewers should remember, each tied to a fact.
   - What the company cares about, from the evaluation's `company_notes` and the posting.
   - Who's in the room: public professional background only.
   - Each likely question with its best story's 60-second version. A story still in draft gets a note to say it out loud before the interview.
   - Each gap: the honest answer and a bridge built only from their facts.
   - Exactly three questions to ask, one showing they did the homework. No extras or "also worth asking" lines; a question from the job fit check that matters more replaces one of the three.
   - For hiring manager and executive rounds, a 30, 60 and 90 day sketch specific to this company.
3. **Offer one practice question now,** unless they said not to: ask it, let them answer, then give the one change that would help most.
4. **Tell them** where the packet is (its path) and the one gap to prepare first. Never end the session before the packet file is written.

## Guards

- Never invent a fact, number or story. A question with no story is a gap; say so.
- Research people only for what they've said publicly about their work.
- Keep every number exactly as it is in their facts. The only figures about their results are their facts' figures: don't add counts of questions, stories or gaps, or any number you worked out.
- Never write a retired fact's number in the packet, not even as a warning. Say "a retired figure" and name the approved fact to use instead.
