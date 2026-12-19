#!/usr/bin/env python3
"""Lint a resume or cover note against the career kit rules and the claims ledger.

Usage:
  python3 career/engine/lint.py <file.pdf|.txt|.md> [more files] [--posting posting.md] [--quiet]

Checks (rules in career/rules/resume-rules.yaml):
  1. banned phrases          4. figure trace: every figure maps to an active, resume-usable claim;
  2. context rules              figures from retired or never-use claims are errors
     (scoped by company)     5. posting echo (with --posting): 4-gram overlap with the posting
  3. page count              6. forbidden sections
  7. voice (warn only): bullet openers, sentence length, AI tells (rules `voice:` block)

Exit code 1 if any file has errors. Last line per file: "LINT PASS|FAIL <file> errors=N warnings=N".
"""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from careerlib import (companies, claim_figures, extract_text, figures_in,  # noqa: E402
                       is_ignorable, load_ledger, load_rules)


def section_scopes(lines: list[str], cos: list[str] | None = None) -> list[str | None]:
    """Assign each line the company section it sits in (resume layout: company name starts a line)."""
    scope, out = None, []
    for ln in lines:
        s = ln.strip()
        for co in (cos or companies()):
            if s.startswith(co):
                scope = co
                break
        if re.match(r"^(Earlier|EDUCATION|Education)\b", s):
            scope = None
        out.append(scope)
    return out


def ngrams(text: str, n: int) -> list[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9']+", text.lower())
    return [tuple(words[i:i + n]) for i in range(len(words) - n + 1)]

BULLET_RE = re.compile(r"^\s*[•\-*–]?\s*\**([A-Z0-9][\w&/'’\- ]{1,38}[\w])\**:\s+(\S.*)$")
LABEL_SMALL_WORDS = {"of", "and", "the", "to", "for", "in", "a", "on", "with", "&", "vs"}
HEADING_RE = re.compile(r"^(Earlier|EDUCATION|Education|HOW I WORK|How I Work|SUMMARY|Summary|EXPERIENCE|Experience)\b")
FIRST_PERSON_OPENERS = {"i", "my", "i'm", "i've", "i’m", "i’ve"}
MIN_VOICE_BULLETS = 5


def _is_label(label: str) -> bool:
    words = label.split()
    return 1 <= len(words) <= 6 and all(w[0].isupper() or w[0].isdigit() or w.lower() in LABEL_SMALL_WORDS for w in words)


def find_bullets(lines: list[str], cos: list[str]) -> list[str]:
    """Return bullet bodies (label stripped). Starts after the first company heading and stops at Education;
    with no company heading, every Label: line counts. Wrapped continuation lines are joined."""
    def is_company(ln: str) -> bool:
        return any(ln.strip().startswith(co) for co in cos)

    started = not any(is_company(ln) for ln in lines)
    bullets: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if is_company(ln):
            started = True
        elif re.match(r"^\s*(Education|EDUCATION)\b", ln):
            started = False
        m = BULLET_RE.match(ln) if started and not is_company(ln) else None
        if not (m and _is_label(m.group(1))):
            i += 1
            continue
        body = m.group(2).strip()
        j = i + 1
        while j < len(lines) and lines[j].strip() and not BULLET_RE.match(lines[j]) \
                and not is_company(lines[j]) and not HEADING_RE.match(lines[j].strip()):
            body += " " + lines[j].strip()
            j += 1
        bullets.append(body)
        i = j
    return bullets


def split_sentences(body: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z$~>])", body.strip()) if s.strip()]


def first_word(body: str) -> str:
    m = re.match(r"[\w'’]+", body.strip().lstrip("*~$"))
    return m.group(0).lower() if m else ""


def voice_findings(lines: list[str], cos: list[str], voice: dict, fmt: dict, is_cover: bool) -> list[str]:
    """Voice-rule findings as warn messages. Bullet metrics skip when fewer than MIN_VOICE_BULLETS bullets exist."""
    msgs: list[str] = []
    if is_cover:
        return msgs
    bullets = find_bullets(lines, cos)
    n = len(bullets)
    if n >= MIN_VOICE_BULLETS:
        openers = [first_word(b) for b in bullets]
        fp_pct = 100 * sum(o in FIRST_PERSON_OPENERS for o in openers) / n
        fp_max = voice.get("bullet_first_person_warn_over_percent", 20)
        if fp_pct > fp_max:
            msgs.append(f"voice: {fp_pct:.0f}% of bullets open with I/My (max {fp_max}%)")
        counts: dict[str, int] = {}
        for o in openers:
            counts[o] = counts.get(o, 0) + 1
        top, top_n = max(counts.items(), key=lambda kv: kv[1])
        top_pct = 100 * top_n / n
        top_max = voice.get("max_single_opener_percent", 25)
        if top_pct > top_max and top not in FIRST_PERSON_OPENERS:
            msgs.append(f"voice: {top_pct:.0f}% of bullets open with '{top}' (max {top_max}%; voice rule 10)")
        min_distinct = voice.get("min_distinct_openers", 8)
        if len(counts) < min_distinct:
            msgs.append(f"voice: {len(counts)} distinct opening words across {n} bullets (min {min_distinct}; voice rule 10)")
        sent_counts = [len(split_sentences(b)) for b in bullets]
        words = [len(s.split()) for b in bullets for s in split_sentences(b)]
        sw = voice.get("sentence_words", {})
        avg = sum(words) / max(1, len(words))
        if sw and not (sw["min_avg"] <= avg <= sw["max_avg"]):
            msgs.append(f"voice: average {avg:.1f} words per bullet sentence (target {sw['min_avg']}-{sw['max_avg']}; voice rule 19)")
        max_s = voice.get("max_sentences_per_bullet", 2)
        long_n = sum(c > max_s for c in sent_counts)
        if long_n:
            msgs.append(f"voice: {long_n} of {n} bullets have more than {max_s} sentences (max {max_s}; voice rule 19)")
    if fmt.get("summary_person") == "first":
        summary = summary_text(lines, cos)
        if summary and not re.search(r"\b(I|I'm|I’m|I've|I’ve|my)\b", summary, re.IGNORECASE):
            msgs.append("voice: summary contains no I/I'm/my (format.summary_person is first; voice rule 1)")
    return msgs


def summary_text(lines: list[str], cos: list[str]) -> str:
    """Text between the headline (first non-empty line) and the first company or section heading."""
    out: list[str] = []
    seen_headline = False
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if BULLET_RE.match(ln) and _is_label(BULLET_RE.match(ln).group(1)):
            break
        if not seen_headline:
            seen_headline = True
            continue
        if any(s.startswith(co) for co in cos) or HEADING_RE.match(s):
            break
        out.append(s)
    return " ".join(out)


def lint_file(path: pathlib.Path, rules: dict, ledger: dict, posting: str | None) -> tuple[int, int, list[str]]:
    text, pages = extract_text(path)
    # rejoin hyphen/line-wrapped sentences for phrase checks, keep lines for scope
    lines = text.splitlines()
    scopes = section_scopes(lines, companies(ledger))
    flat = re.sub(r"\s+", " ", text)
    report: list[str] = []
    errors = warnings = 0

    def flag(sev: str, msg: str):
        nonlocal errors, warnings
        if sev == "error":
            errors += 1
        else:
            warnings += 1
        report.append(f"  {sev.upper():5} {msg}")

    for r in rules.get("banned_phrases", []):
        for m in re.finditer(r["pattern"], flat, re.IGNORECASE):
            ctx = flat[max(0, m.start() - 40): m.end() + 40].strip()
            flag(r["severity"], f"banned '{m.group(0)}': {r['why']} | …{ctx}…")

    for r in rules.get("context_rules", []):
        pat = re.compile(r["pattern"], re.IGNORECASE)
        for i, ln in enumerate(lines):
            if r.get("scope") and scopes[i] != r["scope"]:
                continue
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            prv = lines[i - 1].strip() if i > 0 else ""
            joined = ln.strip() + " " + nxt
            hit_line = pat.search(ln)
            hit_wrap = not hit_line and pat.search(joined) and not pat.search(nxt)
            if not (hit_line or hit_wrap):
                continue
            if r.get("unless") and re.search(r["unless"], prv + " " + joined, re.IGNORECASE):
                continue
            flag(r["severity"], f"{r['id']}: {r['why']} | line {i + 1}: {ln.strip()[:110]}")

    nt = rules.get("number_trace", {})
    if nt.get("enabled"):
        allowed, forbidden = claim_figures(ledger)
        scrub = flat
        for p in nt.get("ignore_patterns", []):
            scrub = re.sub(p, " ", scrub)
        seen = set()
        for f in figures_in(scrub):
            if f in seen or is_ignorable(f, nt.get("ignore_small_integers_below", 13), nt.get("ignore_years", True)):
                continue
            seen.add(f)
            if f in forbidden and f not in allowed:
                flag("error", f"figure {f} comes from retired/never-use claim(s): {', '.join(sorted(forbidden[f]))}")
            elif f not in allowed:
                flag("warn", f"figure {f} does not trace to any active resume claim (add it to the ledger or cut it)")

    fmt = rules.get("format", {})
    if pages and fmt.get("max_pages") and pages > fmt["max_pages"]:
        flag("error", f"{pages} pages; max is {fmt['max_pages']}")
    for sec in fmt.get("forbidden_sections", []):
        if re.search(rf"^\s*{re.escape(sec)}\s*$", text, re.IGNORECASE | re.MULTILINE):
            flag("warn", f"forbidden section heading '{sec}'")

    voice = rules.get("voice", {})
    if voice:
        is_cover = "cover" in path.name.lower()
        for msg in voice_findings(lines, companies(ledger), voice, fmt, is_cover):
            flag("warn", msg)
        for r in voice.get("ai_tells", []):
            for m in re.finditer(r["pattern"], flat, re.IGNORECASE):
                ctx = flat[max(0, m.start() - 40): m.end() + 40].strip()
                flag(r["severity"], f"voice: AI tell '{m.group(0).strip()}': {r['why']} | …{ctx}…")

    if posting:
        pe = rules.get("posting_echo", {})
        n = pe.get("ngram", 4)
        doc = ngrams(flat, n)
        post = set(ngrams(posting, n))
        shared = [g for g in doc if g in post]
        pct = 100 * len(shared) / max(1, len(doc))
        sev = "warn" if pct > pe.get("warn_over_percent", 8) else None
        examples = ", ".join(sorted({" ".join(g) for g in shared})[:6])
        if sev:
            flag(sev, f"posting echo {pct:.1f}% of {n}-grams shared with the posting (limit {pe['warn_over_percent']}%): {examples}")
        else:
            report.append(f"  INFO  posting echo {pct:.1f}% ({examples or 'none'})")

    return errors, warnings, report


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    posting = None
    quiet = "--quiet" in argv
    files = []
    it = iter([a for a in argv if a != "--quiet"])
    for a in it:
        if a == "--posting":
            posting = pathlib.Path(next(it)).read_text(encoding="utf-8")
        else:
            files.append(pathlib.Path(a))
    rules, ledger = load_rules(), load_ledger()
    worst = 0
    for f in files:
        e, w, rep = lint_file(f, rules, ledger, posting)
        if not quiet:
            print(f"== {f}")
            print("\n".join(rep) if rep else "  clean")
        print(f"LINT {'FAIL' if e else 'PASS'} {f} errors={e} warnings={w}")
        worst = max(worst, 1 if e else 0)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
