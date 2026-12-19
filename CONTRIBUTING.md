# Adding to the career kit

The kit stays small on purpose. A change gets in when it clears every line of this bar:

1. **It fits what the kit is for:** one set of approved facts about your career, and what you do with them for a job: check the fit, build the resume, prepare the interview. Anything else belongs in an add-on.
2. **It works on its own.** No other repo, service or account is required.
3. **It works for anyone.** Nothing about one person, company or tool, except where a slot says so.
4. **It has an eval case,** and the case failed before the change and passes after it. A fix comes with the case that would have caught the problem.
5. **The checks pass:** shape and voice (`tests/test_kit.py`, the engine (`career/engine/tests/test_engine.py`)), privacy (`tests/privacy_scan.py`), and every eval case on every run.
6. **It adds no new top-level folder or skill** without an issue that agrees it belongs first.
7. **The docs keep up.** A change that adds or changes what people get updates `docs/product.md`; a change to how it's built updates `docs/architecture.md`, in the same pull request.
8. **Skills from other repositories** come with their license file, the source, the exact version and what changed, listed in `NOTICE.md`. Anything without a license stays out.

Every change goes through a pull request, including the maintainer's. A release is a pull request too: it bumps the version in `.claude-plugin/plugin.json` and adds that version's section to `CHANGELOG.md`. After it merges, `scripts/release.sh` runs every check and eval, tags the version and publishes it. It never commits to main, and it won't publish unless everything passes.
