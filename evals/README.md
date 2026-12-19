# Evals

One case per promise the README makes. Each case seeds a folder, runs one skill, and checks the files it leaves and the reply it gives. A case passes only when every check passes on every run.

Run from the repo root with Claude Code:

```bash
claude plugin eval . --scaffold --allow-tools Write,Edit,Bash
```

- Add `--case <name>` for one case, and `--ablation none --runs 1` for a quick single run while you work.
- By default each case also runs without the plugin. A skill that scores the same without the plugin isn't adding anything.
- A failed case means the skill is wrong or the check is wrong. Fix whichever it is and say which in the changelog. Never lower the bar to get a case through.

New cases come from real failures: when something goes wrong, write the case that would have caught it, watch it fail, then fix the skill.
