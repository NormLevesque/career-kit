# Evals

One case per promise the README makes. Each case seeds a folder, runs one skill, and checks the files it leaves and the reply it gives. A case passes only when every check passes on every run.

Releases run them through the release gate, `scripts/gate.py` (settings in `gate.json`): every case, three runs, the agent under test on Sonnet, Sonnet judges, and a pass only when every check passes on every run. Fixtures run in a temporary folder first, so a broken fixture fails for free. A run that hits a usage limit or a sign-in problem is reported as `GATE INFRA`, not as a failure, and a case that passed on the same files is not run again.

```bash
python3 scripts/gate.py --all          # what a release runs
python3 scripts/gate.py --all --dry    # free: checks and fixtures only, says what would run
```

While you work on one case:

```bash
claude plugin eval . --scaffold --case <name> --ablation none --runs 1 --judge-model sonnet --allow-tools Write,Edit,Bash
```

- A single run is noisy. Confirm a fix with the gate's three runs before you trust it.
- Each check asks one thing. An LLM-judged check holds one question with a concrete PASS and FAIL; anything a pattern can check (a number, a word, a length, a missing name) is a regex check, which costs nothing and never wavers.
- `--ablation with-without` also runs each case without the plugin. A skill that scores the same without the plugin isn't adding anything. Run it when you add a case, not on every release.
- A failed case means the skill is wrong or the check is wrong. Fix whichever it is and say which in the changelog. Never lower the bar to get a case through.

New cases come from real failures: when something goes wrong, write the case that would have caught it, watch it fail, then fix the skill.
