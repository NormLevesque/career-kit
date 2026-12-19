# Career kit

Start with the resumes and reviews you already have, and add each new win as it happens. Then, for every job you look at, it tells you whether the job is worth your time, builds a resume that leads with what that job cares about, and gets you ready for the interview.

## Why

Most of what you've done isn't on your resume. It's spread across old versions, performance reviews, a LinkedIn profile you haven't touched in a while, and your own memory. So every application starts with digging. You rework the last resume, guess which results this job cares about, and prep for the interview from scratch. And you can put real time into a job before you find out it was never a fit.

## What you get

- **Set up my career.** Hand it your resumes, your LinkedIn export, performance reviews, whatever you have. It pulls out every fact a resume could use, says where each came from, asks when two sources disagree, and writes only what you approve. Then it fills the gaps, drafts your interview examples (the stories you tell when someone asks "tell me about a time when...") and sets your must-haves.
- **A job fit check.** Paste a posting. It checks your must-haves, rates how well your facts cover each requirement, looks at the company with sources, and gives a verdict. A script does the scoring from your own weights and pay bands, so the same answers always give the same score.
- **A resume for each job.** In your own words. It leads with what the job cares about, puts your best proof on the page for each thing the job asks for, and tells you where you don't have any. Nothing on it that you haven't approved, and nothing copied from the posting.
- **Interview prep.** Likely questions for the round, each matched to your best example, honest answers for the gaps, questions to ask, and a 30, 60 and 90 day sketch.
- **Alex Rivera,** a made-up person with every file filled in, so you can see the whole thing first.

## Start

1. **Install it.**
   - Claude Code: `/plugin marketplace add NormLevesque/career-kit`, then `/plugin install career-kit@career-kit`.
   - Claude app: download `career-kit.zip` from the latest release on GitHub and upload it under Customize, then Browse plugins.
   - Anything else (ChatGPT, Codex, Cursor): download the kit into the folder you work in as `career-kit/`, point your tool at `career-kit/skills/` and `career-kit/AGENTS.md`, and keep your own `career/` folder beside it.
2. **Get Python ready.** The checks run in Python 3 with PyYAML (`pip install pyyaml`). That's enough for the Word file of your resume. For the PDF, add LibreOffice and `pip install pypdf`. Page previews also need poppler; without it you still get the PDF.
3. **Open the folder you want to work in and say "set up my career."** Have your resume and LinkedIn export handy. It takes about 30 minutes, one question at a time.
4. **Use it.** Share a posting and say "check this job." Then "build my resume for it" and "prep me for the interview."

## Better with the AI OS starter

The kit works on its own. With the [AI OS starter](https://github.com/NormLevesque/ai-os-starter) in the same folder, it takes your career goal from your Spine and writes in your voice.

## What's where

| Folder | What it holds |
|---|---|
| `career/data/` | Your profile, facts and interview examples, and each job's posting, check, resume plan and prep. Keep it private. |
| `career/engine/` | The scripts that check your facts, score a job, build the resume and match questions to your examples. |
| `career/rules/` | Resume rules, the kinds of company and how a resume leads for each, and a starter question bank. Copy any of them into your own `career/rules/` to change it. |
| `skills/` | Set up my career, job fit, resume build and interview prep. |
| `examples/alex/` | A complete setup for a made-up person. |

## Works with

Skills use the open [Agent Skills](https://agentskills.io) format, so they run in Claude, ChatGPT, Codex, Cursor and other tools. Everything here is tested on Claude.

## Credit and license

Code is MIT. Writing is CC BY 4.0. See `NOTICE.md`.

Want to add something? See `CONTRIBUTING.md`. If something here helps you, or you find a better way, open an issue.
