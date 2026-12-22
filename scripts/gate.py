#!/usr/bin/env python3
"""Release gate 1.3: the one check every release runs, the same in every repo.

Every repo carries a byte-identical copy as scripts/gate.py; what differs per repo lives in
gate.json at the repo root. The canonical copy and its tests live with the release tooling
(scripts/release-gate/ there). Never edit a copy: change the canonical file, run its tests,
then copy it with that folder's sync script.

What it does, in order:
  0. guards    free, and they cannot be turned off from gate.json:
     floors    gate.json may not go below 3 runs, may not judge or test on Haiku, and must
               keep a cost ceiling. The 1.0 bar is fixed in this file.
     notes     an existing eval check (grader, case.yaml, prompt.md, fixtures) that was changed
               or removed needs a line in the release notes or changelog that mentions evals,
               saying what changed and why.
     coverage  a new skill ships with at least one eval case (evals/<skill>/).
  1. checks    the repo's own commands from gate.json (tests, build, privacy). Free.
  2. evals     only if the repo has an evals/ folder:
     a. pick     the cases a change can reach: a case's own files, its skill, the skill's
                 listed dependencies, or a shared file. --all (and the public tier) runs
                 every case.
     b. cache    a case that already passed with the same files (the files that case can
                 reach, as in step a) and the same models and settings is not run again. A
                 retry after a push or publish failure costs nothing, a rerun after a usage
                 limit only runs what is left, and fixing one skill reruns only its cases.
     c. scaffold every picked case's fixtures run in a temporary folder first, so a broken
                 fixture fails here for free instead of inside a paid run.
     d. account  one tiny model call. A sign-in or usage-limit problem stops here.
     e. run      claude plugin eval with the plugin arm only, pinned models (the agent on
                 the model the skill really runs on, judges on Sonnet), every check passing
                 on every run (threshold 1.0, never lowered).
     quarantine  a case tagged `quarantined` in its case.yaml skips releases (said in the
                 summary) but still runs with --all, so the weekly run keeps reporting it.
                 Quarantine is a release-bar change: the owner's call, with a release-notes line.
     f. sort     a run that ended on a usage limit, rate limit, overload or sign-in problem
                 is INFRA: nothing is wrong with the work, so the gate stops and says so.
                 A real failure found in the same run still wins: it is reported as FAIL,
                 with the cases the limit kept from running. A broken scaffold or
                 interrupted run is retried once. Results land in the main checkout's
                 evals/results, also when the gate runs in a release's temporary worktree.

Last line, always one of:
  GATE OK <summary> | GATE DRY OK <summary> | GATE FAIL <step>: <reason> | GATE INFRA <step>: <reason>
Exit codes: 0 ok, 1 fail (fix the work or the check), 3 infra (retry later, nothing to fix).

Usage: python3 scripts/gate.py [--tier private|public] [--base REF] [--all] [--dry]
                               [--no-evals] [--no-cache] [--ablation none|with-without]
                               [--deny PATH] [--record PATH]
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

VERSION = "1.3"

DEFAULTS = {
    "tier": "private",
    "checks": [],
    "evals": {
        "model": "sonnet",          # agent under test, unless a case pins execution.model
        "judge_model": "sonnet",    # the tool's default judge is haiku, which was the main source of flaky verdicts
        "runs": 3,
        "concurrency": 3,
        "allow_tools": "",
        "max_cost_usd": 25,
        "shared": None,             # None: any file not ignored can reach every case
        "depends": {},              # skill -> path prefixes it reads
        "ignore": [],
    },
}

# Files that never change what a skill does. Repos add more in gate.json evals.ignore.
BASE_IGNORE = [
    "README.md", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE", "LICENSE-docs.md", "NOTICE.md",
    ".gitignore", ".github/", "docs/", "tests/", "gate.json", "scripts/gate.py",
    "scripts/release.sh", "scripts/ship.sh", "scripts/ship.conf", "scripts/release-gate/",
    "evals/README.md", "evals/results/", "evals/calibration/",
]
VERSION_FILES = [".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "package.json", "package-lock.json"]

INFRA_RE = re.compile(
    r"hit your .*limit|usage limit|out of usage|rate.?limit|\b429\b|overloaded|\b529\b|not logged in|"
    r"please run /login|authenticat|credential|invalid api key|api error|ECONNRESET|ETIMEDOUT|"
    r"ENOTFOUND|socket hang up|internal server error", re.I)
RETRY_RE = re.compile(r"scaffold failed|interrupted", re.I)

RESULT = None


def log(msg):
    print("[gate] " + msg, file=sys.stderr, flush=True)


def finish(kind, step, reason, code):
    line = "GATE %s %s: %s" % (kind, step, reason) if step else "GATE %s %s" % (kind, reason)
    if RESULT is not None:
        RESULT["line"] = line
    print(line, flush=True)
    sys.exit(code)


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, **kw)


def git(*args, check=True, env=None):
    p = run(["git"] + list(args), env=env)
    if check and p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), p.stderr.strip()))
    return p.stdout


def load_config(root):
    cfg = json.loads(json.dumps(DEFAULTS))
    path = os.path.join(root, "gate.json")
    if os.path.exists(path):
        try:
            user = json.load(open(path))
        except ValueError as e:
            finish("FAIL", "config", "gate.json is not valid JSON (%s)" % e, 1)
        for k, v in user.items():
            if k == "evals":
                cfg["evals"].update(v)
            elif not k.startswith("_"):
                cfg[k] = v
    return cfg


# ---------------------------------------------------------------- what changed
def default_base(tier):
    if tier == "public":
        p = run(["git", "describe", "--tags", "--abbrev=0", "--match", "v*"])
        if p.returncode == 0 and p.stdout.strip():
            return p.stdout.strip()
    for ref in ("origin/main", "@{u}"):
        if run(["git", "rev-parse", "--verify", "--quiet", ref]).returncode == 0:
            return ref
    return None


def changed_paths(base):
    """Files that differ between base and the working tree (committed, staged, unstaged, untracked)."""
    files = set(git("diff", "--name-only", base).split())
    files |= set(git("ls-files", "--others", "--exclude-standard").split())
    out = []
    for f in sorted(files):
        if f in VERSION_FILES:
            d = git("diff", "-U0", base, "--", f, check=False)
            body = [l for l in d.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
            if all('"version"' in l for l in body):
                continue   # a version bump alone changes no behavior
        out.append(f)
    return out


def under(path, prefixes):
    for p in prefixes:
        if p.endswith("/") and path.startswith(p):
            return True
        if path == p or path.startswith(p.rstrip("/") + "/"):
            return True
    return False


# ---------------------------------------------------------------- cases
def read_field(text, key):
    m = re.search(r"^\s*%s:\s*['\"]?([^'\"\n#]+?)['\"]?\s*$" % re.escape(key), text, re.M)
    return m.group(1).strip() if m else None


def find_cases(root, eval_dir="evals"):
    cases = []
    base = os.path.join(root, eval_dir)
    if not os.path.isdir(base):
        return cases
    for dirpath, dirnames, filenames in os.walk(base):
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        dirnames[:] = sorted(d for d in dirnames if d not in ("results", "calibration", "mocks", "node_modules") and not d.startswith("."))
        if "case.yaml" not in filenames and "prompt.md" not in filenames:
            continue
        text = ""
        for fn in ("case.yaml", "prompt.md"):
            if fn in filenames:
                text += open(os.path.join(dirpath, fn), encoding="utf-8", errors="replace").read() + "\n"
        parts = rel.split("/")
        cases.append({
            "name": read_field(text, "name") or parts[-1],
            "dir": rel,
            "skill": parts[1] if len(parts) > 2 else parts[-1],
            "scaffold": read_field(text, "scaffold_script"),
            "model": read_field(text, "model"),
            "tags": re.findall(r"[\w-]+", (re.search(r"^tags:\s*\[(.*?)\]", text, re.M) or re.search("()", "")).group(1)),
        })
        dirnames[:] = []   # everything inside a case belongs to it
    return cases


def reach(f, cases, ev):
    """The cases one file can affect: its own case, else its skill's cases (skill folder, the skill's
    eval folder, listed dependencies), else every case for a shared file."""
    if under(f, BASE_IGNORE + list(ev.get("ignore") or [])):
        return []
    own = [c for c in cases if under(f, [c["dir"] + "/"])]
    if own:
        return own   # a file inside one case's folder belongs to that case alone
    depends = ev.get("depends") or {}
    hits = [c for c in cases
            if under(f, ["evals/%s/" % c["skill"], "skills/%s/" % c["skill"]] + list(depends.get(c["skill"], [])))]
    if not hits and not f.startswith(("evals/", "skills/")):
        shared = ev.get("shared")
        if shared is None or under(f, shared):
            hits = list(cases)
    return hits


def pick_cases(cases, changed, ev, run_all):
    if run_all:
        return list(cases), "every case"
    picked, why = [], {}
    for f in changed:
        for c in reach(f, cases, ev):
            if c["name"] not in why:
                picked.append(c)
                why[c["name"]] = f
    reason = ", ".join("%s (%s)" % (c["name"], why[c["name"]]) for c in picked)
    return picked, reason


# ---------------------------------------------------------------- cache
def tree_hash(root):
    fd, idx = tempfile.mkstemp(prefix="gate-index-")
    os.close(fd)
    os.unlink(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        if run(["git", "rev-parse", "--verify", "--quiet", "HEAD"]).returncode == 0:
            git("read-tree", "HEAD", env=env)
        git("add", "-A", env=env)
        return git("write-tree", env=env).strip()
    finally:
        if os.path.exists(idx):
            os.unlink(idx)


def cache_dir():
    d = os.path.join(git("rev-parse", "--git-common-dir").strip(), "release-gate")
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


def case_fingerprints(cases, ev):
    """One hash per case over exactly the files that case can reach (reach()), as they are now,
    committed or not. A version bump alone does not change it."""
    tree = tree_hash(None)
    fps = {c["name"]: hashlib.sha256() for c in cases}
    for entry in git("ls-tree", "-r", "-z", tree).split("\0"):
        if not entry:
            continue
        meta, path = entry.split("\t", 1)
        sha = meta.split()[2]
        hits = reach(path, cases, ev)
        if not hits:
            continue
        if path in VERSION_FILES:   # hash the file without its version lines
            body = git("cat-file", "-p", sha, check=False)
            sha = hashlib.sha256("\n".join(l for l in body.splitlines() if '"version"' not in l).encode()).hexdigest()
        for c in hits:
            fps[c["name"]].update(("%s %s\n" % (path, sha)).encode())
    return {k: v.hexdigest() for k, v in fps.items()}


def case_key(fp, case, settings):
    blob = json.dumps({"files": fp, "case": case["name"], "settings": settings}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


def main_checkout(root):
    """The main working tree, also from inside a linked worktree (where results must survive)."""
    p = run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"])
    common = p.stdout.strip() if p.returncode == 0 else ""
    if common and os.path.basename(common) == ".git" and os.path.isdir(os.path.dirname(common)):
        return os.path.dirname(common)
    return root


# ---------------------------------------------------------------- guards
FLOOR_RUNS = 3
STRONG_MODEL = re.compile(r"^(sonnet|opus|claude-(sonnet|opus)[\w.-]*)$")


def check_floors(ev):
    bad = []
    try:
        if int(ev.get("runs", 0)) < FLOOR_RUNS:
            bad.append("runs is %s; the floor is %d" % (ev.get("runs"), FLOOR_RUNS))
    except (TypeError, ValueError):
        bad.append("runs is not a number")
    for k in ("model", "judge_model"):
        if not STRONG_MODEL.match(str(ev.get(k, ""))):
            bad.append("%s is '%s'; it must be sonnet or opus (model selection rule)" % (k, ev.get(k)))
    try:
        if not float(ev.get("max_cost_usd", 0)) > 0:
            bad.append("max_cost_usd must be a positive ceiling")
    except (TypeError, ValueError):
        bad.append("max_cost_usd is not a number")
    if bad:
        finish("FAIL", "floors", "gate.json is below the release floor: %s. Floors live in scripts/gate.py and change only as a release-tooling change the owner asked for" % "; ".join(bad), 1)


EVAL_FILE = re.compile(r"^evals/.+/(graders/[^/]+|case\.yaml|prompt\.md|fixtures\.sh)$")
NOTES = ("docs/release-notes.md", "CHANGELOG.md", "standards/CHANGELOG.md")


def check_eval_changes(base):
    """Changing or removing an existing check is allowed, but never silently."""
    st = git("diff", "--name-status", "-M", base, check=False).splitlines()
    touched = []
    for line in st:
        parts = line.split("\t")
        code = parts[0][:1]
        if code in "MDR" and EVAL_FILE.match(parts[1]) and not parts[1].startswith(("evals/results/", "evals/calibration/")):
            touched.append(parts[1])
    if not touched:
        return
    added = git("diff", "-U0", base, "--", *NOTES, check=False)
    lines = [l for l in added.splitlines() if l.startswith("+") and not l.startswith("+++")]
    if any(re.search(r"\beval", l, re.I) for l in lines):
        return
    finish("FAIL", "eval-notes", "%d existing eval check(s) changed or removed (%s%s) with no release-notes or changelog line about evals. Say what changed and why (the skill was wrong, or the check was)" % (
        len(touched), ", ".join(touched[:3]), ", ..." if len(touched) > 3 else ""), 1)


def check_new_skills(base, root):
    st = git("diff", "--name-status", base, check=False).splitlines()
    st += ["A\t" + f for f in git("ls-files", "--others", "--exclude-standard").split()]
    missing = []
    for line in st:
        parts = line.split("\t")
        m = re.match(r"^skills/([^/]+)/SKILL\.md$", parts[-1])
        if parts[0][:1] == "A" and m and not find_cases_for(root, m.group(1)):
            missing.append(m.group(1))
    if missing:
        finish("FAIL", "coverage", "new skill(s) with no eval case: %s. Add at least one case under evals/<skill>/ before it ships" % ", ".join(sorted(set(missing))), 1)


def find_cases_for(root, skill):
    return [c for c in find_cases(root) if c["skill"] == skill]


# ---------------------------------------------------------------- steps
def run_checks(cmds, deny):
    env = dict(os.environ, GATE_DENY=("--deny %s" % deny) if deny else "")
    for cmd in cmds:
        log("check: " + cmd)
        p = subprocess.run(["bash", "-c", cmd], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        if p.returncode != 0:
            sys.stderr.write("\n".join(p.stdout.splitlines()[-25:]) + "\n")
            finish("FAIL", "checks", "'%s' failed (last lines above)" % cmd, 1)


def preflight_scaffolds(root, cases):
    bad = []
    for c in cases:
        if not c["scaffold"]:
            continue
        script = os.path.join(root, c["dir"], c["scaffold"])
        if not os.path.exists(script):
            bad.append("%s: %s is missing" % (c["name"], c["scaffold"]))
            continue
        ws = tempfile.mkdtemp(prefix="gate-scaffold-")
        home = os.path.join(ws, ".home")
        os.makedirs(home)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home, "TMPDIR": tempfile.gettempdir(), "TERM": "dumb", "LANG": os.environ.get("LANG", "C.UTF-8")}
        try:
            p = subprocess.run(["bash", script], cwd=ws, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)
            if p.returncode != 0:
                bad.append("%s: %s exited %d: %s" % (c["name"], c["scaffold"], p.returncode, " ".join(p.stdout.split()[-30:])))
        except subprocess.TimeoutExpired:
            bad.append("%s: %s ran past 120s" % (c["name"], c["scaffold"]))
        finally:
            shutil.rmtree(ws, ignore_errors=True)
    if bad:
        for b in bad:
            log("scaffold: " + b)
        finish("FAIL", "scaffold", "%d case fixture(s) broken before any paid run: %s" % (len(bad), bad[0][:200]), 1)


def preflight_account():
    if not shutil.which("claude"):
        finish("INFRA", "account", "Claude Code (claude) is not on PATH, so evals cannot run here", 3)
    try:
        p = run(["claude", "-p", "Reply with the single word OK.", "--model", "haiku", "--max-turns", "1"], timeout=120)
    except subprocess.TimeoutExpired:
        finish("INFRA", "account", "a one-line test call to Claude timed out; check the connection and rerun", 3)
    out = (p.stdout + " " + p.stderr).strip()
    if p.returncode != 0 or INFRA_RE.search(out) or "OK" not in out.upper():
        finish("INFRA", "account", "Claude is not ready to run evals (%s); nothing was spent on cases, rerun when it clears" % " ".join(out.split())[:220], 3)


def claude_version():
    p = run(["claude", "--version"]) if shutil.which("claude") else None
    return p.stdout.strip() if p and p.returncode == 0 else "unknown"


def eval_cmd(ev, names, out_dir, ablation, any_scaffold):
    cmd = ["claude", "plugin", "eval", "."]
    if names is not None:
        cmd += ["--case", names]
    cmd += ["--ablation", ablation, "--runs", str(ev["runs"]), "-j", str(ev["concurrency"]),
            "--judge-model", ev["judge_model"], "--threshold", "1.0", "--trust-plugin", "--no-publish",
            "--max-cost-usd", str(ev["max_cost_usd"]), "--output-dir", out_dir,
            "--json", os.path.join(out_dir, "gate-result.json")]
    if any_scaffold:
        cmd.append("--scaffold")
    if ev.get("allow_tools"):
        cmd += ["--allow-tools"] + [t for t in re.split(r"[,\s]+", ev["allow_tools"]) if t]
    return cmd


def judge_case(case_doc):
    """-> ('pass'|'fail'|'infra'|'retry', detail)"""
    runs = (case_doc.get("arms") or {}).get("with") or []
    if not runs:
        return "retry", "no runs recorded"
    for r in runs:
        err = r.get("error") or ""
        if err and INFRA_RE.search(err):
            return "infra", err
    for r in runs:
        err = r.get("error") or ""
        if err and RETRY_RE.search(err):
            return "retry", err
    score = (case_doc.get("aggregates") or {}).get("score")
    if score is None:
        score = min((r.get("score") or 0) for r in runs)
    if score >= 0.9999 and all(r.get("passed") for r in runs):
        return "pass", ""
    failed = {}
    for r in runs:
        if r.get("error"):
            failed.setdefault("run error: " + r["error"][:80], [0, ""])[0] += 1
        for g in r.get("graders") or []:
            if not g.get("passed", True) and g.get("scored", True):
                e = failed.setdefault(g.get("name"), [0, (g.get("explanation") or "")[:160]])
                e[0] += 1
    detail = "; ".join("%s failed %d of %d runs%s" % (k, v[0], len(runs), (" (" + v[1] + ")") if v[1] else "") for k, v in failed.items())
    return "fail", detail or "score %.2f below 1.0" % score


def run_evals(root, cfg, args, tier):
    global RESULT
    ev = cfg["evals"]
    cases = find_cases(root)
    if not cases:
        return "no evals"
    run_all = args.all or tier == "public"
    if run_all:
        picked, reason = pick_cases(cases, [], ev, True)
    else:
        base = args.base or default_base(tier)
        if not base:
            picked, reason = pick_cases(cases, [], ev, True)
            reason = "no base to compare with, so every case"
        else:
            picked, reason = pick_cases(cases, changed_paths(base), ev, False)
            if not picked:
                return "evals skipped: no change since %s reaches a case" % base
    quarantined = [] if args.all else [c for c in picked if "quarantined" in c["tags"]]
    if quarantined:
        picked = [c for c in picked if c not in quarantined]
        log("quarantined, not run at release (the weekly --all run still runs them): " + ", ".join(c["name"] for c in quarantined))
        if not picked:
            return "evals skipped: only quarantined case(s) reached (%s)" % ", ".join(c["name"] for c in quarantined)
    log("evals: %d of %d case(s): %s" % (len(picked), len(cases), reason))

    settings = {"model": ev["model"], "judge": ev["judge_model"], "runs": ev["runs"], "ablation": args.ablation,
                "tools": ev.get("allow_tools", ""), "claude": claude_version(), "gate": VERSION}
    fps = case_fingerprints(cases, ev)
    cdir = cache_dir()
    todo = []
    for c in picked:
        key = case_key(fps[c["name"]], c, settings)
        if not args.no_cache and os.path.exists(os.path.join(cdir, key + ".pass")):
            log("cached pass: %s (already passed with these files and settings)" % c["name"])
        else:
            c["key"] = key
            todo.append(c)

    preflight_scaffolds(root, todo)
    if args.dry:
        return "would run %d case(s) x %d runs on %s (judge %s); %d already passed with these files" % (
            len(todo), ev["runs"], ev["model"], ev["judge_model"], len(picked) - len(todo))
    if not todo:
        return "evals: %d case(s) already passed with these files and settings" % len(picked)
    preflight_account()

    env = dict(os.environ, ANTHROPIC_MODEL=ev["model"])
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    spent, secs, failures, infra = 0.0, 0, [], []
    results_root = main_checkout(root)
    queue = [(c, 0) for c in todo]
    # one call for the whole set when every case is due (fastest); otherwise one call per case
    batch = len(todo) == len(cases) and not any(c["name"] == "" for c in todo)
    while queue:
        if batch:
            group, names = [c for c, _ in queue], None
        else:
            group, names = [queue[0][0]], queue[0][0]["name"]
        attempt = queue[0][1]
        out_dir = os.path.join(results_root, "evals", "results", "%s-gate%s" % (stamp, "" if names is None else "-" + re.sub(r"[^\w-]", "", names)))
        os.makedirs(out_dir, exist_ok=True)
        cmd = eval_cmd(ev, names, out_dir, args.ablation, any(c["scaffold"] for c in group))
        log("run: %s%s" % ("all cases" if names is None else names, " (retry)" if attempt else ""))
        t0 = time.time()
        p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        secs += int(time.time() - t0)
        doc_path = os.path.join(out_dir, "gate-result.json")
        if not os.path.exists(doc_path):
            msg = " ".join((p.stderr or p.stdout).split())[-300:]
            if INFRA_RE.search(msg):
                finish("INFRA", "evals", "%s; nothing is wrong with the work, rerun when it clears" % msg, 3)
            finish("FAIL", "evals", "claude plugin eval exited %d without a result: %s" % (p.returncode, msg), 1)
        doc = json.load(open(doc_path))
        spent += doc.get("costUsd") or 0
        if doc.get("partial"):
            finish("INFRA", "evals", "stopped early (%s); passed cases are kept, rerun to finish" % (doc.get("partialReason") or "cost ceiling or credential"), 3)
        by_name = {c["name"]: c for c in doc.get("cases", [])}
        next_queue = []
        for c in group:
            verdict, detail = judge_case(by_name.get(c["name"], {}))
            if verdict == "pass":
                open(os.path.join(cdir, c["key"] + ".pass"), "w").write(json.dumps({"case": c["name"], "at": stamp}))
                log("pass: " + c["name"])
            elif verdict == "infra":
                infra.append((c["name"], " ".join(detail.split())[:200]))
                log("not run (infra): %s: %s" % (c["name"], detail[:120]))
            elif verdict == "retry" and attempt == 0:
                log("retry once: %s (%s)" % (c["name"], detail[:120]))
                next_queue.append((c, 1))
            else:
                failures.append("%s: %s" % (c["name"], detail))
                log("FAIL %s: %s" % (c["name"], detail))
        queue = next_queue + ([] if batch else queue[1:])
        batch = False   # retries go one case at a time
        if infra:
            break   # a usage limit or sign-in problem: running more now only burns more
    if infra and failures:
        finish("FAIL", "evals", "%d case(s) failed: %s. %d more not run (%s), so rerun after fixing. Results in %s/evals/results; fix the skill or the check, never the bar" % (
            len(failures), failures[0][:300], len(infra) + len(queue), infra[0][1][:120], os.path.basename(results_root)), 1)
    if infra:
        finish("INFRA", "evals", "%s: %s. Nothing is wrong with the work; cases that passed are kept, rerun when it clears" % infra[0], 3)
    if RESULT is not None:
        RESULT.update({"cost_usd": round(spent, 2), "minutes": round(secs / 60.0, 1), "cases": [c["name"] for c in picked]})
    if failures:
        finish("FAIL", "evals", "%d of %d case(s) failed: %s. Read %s/evals/results, then fix the skill or the check, never the bar ($%.2f, %d min)" % (
            len(failures), len(picked), failures[0][:300], os.path.basename(results_root), spent, secs // 60), 1)
    return "evals: %d case(s) x %d runs passed on %s, judge %s ($%.2f, %d min)" % (len(picked), ev["runs"], ev["model"], ev["judge_model"], spent, secs // 60)


def main(argv=None):
    global RESULT
    ap = argparse.ArgumentParser(description="Release gate: checks, then the evals a change can reach.")
    ap.add_argument("--tier", choices=["private", "public"])
    ap.add_argument("--base", help="git ref the release is measured from (private: origin/main; public: last v* tag)")
    ap.add_argument("--all", action="store_true", help="run every eval case, not only the ones a change reaches")
    ap.add_argument("--dry", action="store_true", help="run the free checks and fixture preflight, then say what would run")
    ap.add_argument("--no-evals", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--ablation", default="none", choices=["none", "with-without"])
    ap.add_argument("--deny", help="private deny list for the privacy check (passed to checks as $GATE_DENY)")
    ap.add_argument("--record", help="append a JSON line with the result to this file")
    args = ap.parse_args(argv)

    try:
        root = git("rev-parse", "--show-toplevel").strip()
    except RuntimeError:
        finish("FAIL", "init", "not inside a git repository", 1)
    os.chdir(root)
    cfg = load_config(root)
    tier = args.tier or cfg.get("tier", "private")
    RESULT = {"repo": os.path.basename(root), "tier": tier, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if args.record:
        import atexit

        def _record():
            try:
                with open(args.record, "a") as fh:
                    fh.write(json.dumps(RESULT) + "\n")
            except OSError:
                pass
        atexit.register(_record)

    if os.path.isdir(os.path.join(root, "evals")) or os.path.isdir(os.path.join(root, "skills")):
        check_floors(cfg["evals"])
        base = args.base or default_base(tier)
        if base:
            check_eval_changes(base)
            check_new_skills(base, root)
    run_checks(cfg.get("checks") or [], args.deny)
    summary = "checks passed"
    if os.environ.get("RELEASE_GATE_NO_EVALS") == "1":   # tests of the release scripts themselves
        args.no_evals = True
        summary += "; evals off (RELEASE_GATE_NO_EVALS)"
    if not args.no_evals:
        summary += "; " + run_evals(root, cfg, args, tier)
    finish("DRY OK" if args.dry else "OK", None, "%s | %s tier | %s" % (os.path.basename(root), tier, summary), 0)


if __name__ == "__main__":
    main()
