# Changelog

## 0.1.0 (2026-12-19)

- Fixed, from the first full gate run: resume build builds from approved facts and holds back an unapproved number instead of stopping to ask, then says where the file is and names each gap; job fit names the failed must-have in the verdict line, keeps must-haves (theirs) apart from the posting's requirements, and counts the report before sending; interview prep honors "don't ask me anything," always writes the packet (even when the round's date looks past) and says where it is, and adds no worked-out counts; set up my career names the source of every role and degree, not just every fact.
- Releases run one gate, `scripts/gate.py` (settings in `gate.json`): tests and the privacy check, then every eval case three times with the agent under test on Sonnet and Sonnet judges. Fixtures run in a temporary folder first, so a broken fixture fails before anything is spent. A usage limit or sign-in problem stops the release as `RELEASE INFRA` instead of failing it, and a case that passed on the same files isn't run again. `--dry` shows what would run; `--publish-only` no longer reruns the evals. Pull requests run the same gate without the evals. The gate won't run below three runs or with Haiku, fails when an existing eval check changes without a changelog line about it, and fails when a new skill has no eval case.
- Evals: every check that judged several things at once is now one check per thing, and anything a pattern can check (a number, a word, a length, a name that must not appear) is a regex check. Judges run on Sonnet instead of the tool's default, Haiku, which passed and failed the same work in the same run. The checks were wrong to be bundled, not the skills; no requirement was dropped.
- Set up my career: builds your facts, stories and profile from resumes, a LinkedIn export, reviews or your answers, with your approval on every fact.
- Job fit check: must-haves, how well your facts cover each requirement, a company check with sources, and a score the script works out from your own weights and pay bands.
- Resume build: a tailored resume where every number traces to a fact, checked for posting echo and must-have coverage.
- Interview prep: likely questions mapped to your stories, honest answers for gaps, and questions to ask.
- Alex Rivera, a made-up person with every file filled in.
- Checks for shape, voice, privacy and the engine, and an eval case per skill.
