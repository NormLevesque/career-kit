#!/usr/bin/env python3
"""Build a resume from a spec + the claims ledger. No career facts live in this file.

Usage:
  python3 career/engine/build.py <spec.yaml> [--out DIR] [--no-pdf]

What it does (the resume checks in the career kit):
  1. Ledger trace: every line cites claim ids; each cited claim must be active with usage = resume;
     every figure in the line must appear in one of the claims it cites.
  2. Renders DOCX from career/templates/resume-shell.docx (styles only) and converts to PDF with LibreOffice.
  3. Render check: page count <= rules.format.max_pages, last page not near-empty, PNG previews written.
  4. Preflight: resolves LibreOffice (soffice on PATH, else the macOS app bundle). If it is missing the DOCX
     is still written, a "render:" gate error is raised, and the build fails without a traceback.
  5. Parse check (approximates an applicant tracking system): extracts the resume PDF text and verifies
     the candidate name, every company name, every role title and every date range this file wrote for the
     company and title lines appear (case-insensitive, whitespace and dash normalized), and that companies
     appear in spec order. Each miss is a "parse:" gate error.
  6. Writes build.json (spec, claims cited, ledger version, date) beside the PDF: the record of what was sent.

Exit 1 on any error. Last line: "BUILD PASS|FAIL <pdf> errors=N warnings=N".
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from careerlib import DATA, ROOT, TEMPLATES, extract_text, figures_in, is_ignorable, load_ledger, load_rules, load_yaml  # noqa: E402

SHELL = TEMPLATES / "resume-shell.docx"
MAC_SOFFICE = pathlib.Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# ------------------------------------------------------------------ paragraph archetypes (structure only)
BODY_FONT, HEAD_FONT, INK, GREY = "Arial", "Georgia", "2B2B2B", "6B6B6B"


def e(s: str) -> str:
    return escape(s, {"'": "&apos;", '"': "&quot;"})


def run(text, font=BODY_FONT, sz=20, b=False, i=False, color=None, spacing=None, tab=False):
    rpr = f'<w:rFonts w:ascii="{font}" w:cs="{font}" w:eastAsia="{font}" w:hAnsi="{font}"/>'
    if b:
        rpr += "<w:b/><w:bCs/>"
    if i:
        rpr += "<w:i/><w:iCs/>"
    if color:
        rpr += f'<w:color w:val="{color}"/>'
    if spacing:
        rpr += f'<w:spacing w:val="{spacing}"/>'
    rpr += f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>'
    t = ("<w:tab/>" if tab else "") + f'<w:t xml:space="preserve">{e(text)}</w:t>'
    return f"<w:r><w:rPr>{rpr}</w:rPr>{t}</w:r>"


def para(runs, after=0, before=0, tabs=False, border=False, line=None, bullet=False, keep=False):
    ppr = "<w:keepNext/>" if keep else ""
    if bullet:
        ppr += '<w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>'
    if border:
        ppr += '<w:pBdr><w:bottom w:val="single" w:color="999999" w:sz="4" w:space="2"/></w:pBdr>'
    if tabs:
        ppr += '<w:tabs><w:tab w:val="right" w:pos="10512"/></w:tabs>'
    sp = f'<w:spacing w:after="{after}"'
    if before:
        sp += f' w:before="{before}"'
    if line:
        sp += f' w:line="{line}"'
    ppr += sp + "/>"
    return f"<w:p><w:pPr>{ppr}</w:pPr>{''.join(runs)}</w:p>"


def p_name(t):            return para([run(t, HEAD_FONT, 44, color=INK)])
def p_headline(t):        return para([run(t, sz=21, color=INK)], after=40)
def p_contact(t):         return para([run(t, sz=19, color=GREY)], after=60)
def p_summary(t):         return para([run(t, sz=20)], after=80, line=252)
def p_section(t):         return para([run(t.upper(), HEAD_FONT, 20, b=True, color=INK, spacing=30)], after=80, before=200, border=True, keep=True)
def p_bullet(label, t, keep=False): return para([run(label + ": ", b=True), run(t)], after=50, line=252, bullet=True, keep=keep)
def p_company(name, dates): return para([run(name, sz=22, b=True), run(dates, sz=19, color=GREY, tab=True)], before=120, tabs=True, keep=True)
def p_subline(t):         return para([run(t, sz=19, i=True, color=GREY)], after=40, keep=True)
def p_title(t, dates=None):
    rs = [run(t, sz=20, i=True)] + ([run(dates, sz=18, color=GREY, tab=True)] if dates else [])
    return para(rs, tabs=True, after=0 if dates else 40, keep=True)
def p_intro(t):           return para([run(t, sz=19, color=GREY)], after=60, before=60, keep=True)
def p_plain(t, sz=19):    return para([run(t, sz=sz)], after=40)
def p_edu(t):             return para([run(t, sz=20)], after=20)


# ------------------------------------------------------------------ helpers
def ym(s) -> str:
    s = str(s)
    if s.lower() == "present":
        return "Present"
    parts = s.split("-")
    if len(parts) < 2:                       # a year on its own
        return parts[0]
    y, m = parts[:2]
    return f"{MONTHS[int(m) - 1]} {y}"


def span(roles) -> str:
    starts = sorted(str(r["start"]) for r in roles)
    ends = [str(r["end"]) for r in roles]
    end = "Present" if any(x.lower() == "present" for x in ends) else ym(sorted(ends)[-1])
    return f"{ym(starts[0])} – {end}"


def resolve_soffice() -> str | None:
    """Path to the LibreOffice converter, or None when it is not installed."""
    found = shutil.which("soffice")
    if found:
        return found
    found = shutil.which("libreoffice")
    if found:
        return found
    for cand in (MAC_SOFFICE, pathlib.Path.home() / "Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if cand.exists():
            return str(cand)
    return None


def _norm_text(s: str) -> str:
    """Lowercase, unify dashes, collapse whitespace: how the parse check compares text."""
    return re.sub(r"\s+", " ", re.sub("[\u2010\u2011\u2012\u2013\u2014\u2015\u2212]", "-", s)).strip().lower()


def parse_check(gate: "Gate", pdf_text: str, expected: dict) -> None:
    """Parse check: the extracted PDF text still contains what the resume wrote, with companies in spec order."""
    hay = _norm_text(pdf_text)
    for label, items in (("name", [expected["name"]]), ("company", expected["companies"]),
                         ("title", expected["titles"]), ("date", expected["dates"])):
        for x in items:
            if _norm_text(x) not in hay:
                gate.err(f"parse: '{x}' not found in extracted PDF text")
    positions = []
    for co, dates in expected["company_lines"]:
        pos = hay.find(_norm_text(f"{co} {dates}"))
        if pos >= 0:
            positions.append((pos, co))
    for (prev_pos, prev_co), (pos, co) in zip(positions, positions[1:]):
        if pos < prev_pos:
            gate.err(f"parse: company '{co}' appears before '{prev_co}' (spec order violated)")


class Gate:
    def __init__(self):
        self.errors, self.warnings, self.lines = 0, 0, []

    def err(self, m):
        self.errors += 1
        self.lines.append(f"  ERROR {m}")

    def warn(self, m):
        self.warnings += 1
        self.lines.append(f"  WARN  {m}")


def trace(gate: Gate, where: str, text: str, cited: list[str], claims: dict, rules: dict, allow_uncited=False):
    """Trace check: the line's claims are usable and every figure in it comes from them."""
    if not cited:
        if allow_uncited:
            gate.warn(f"{where}: no claim cited (self-description without a proof hook)")
        else:
            gate.err(f"{where}: no claim cited")
    figs_ok: set[str] = set()
    for cid in cited:
        c = claims.get(cid)
        if not c:
            gate.err(f"{where}: unknown claim '{cid}'")
            continue
        if c.get("status") != "active":
            gate.err(f"{where}: claim '{cid}' is {c.get('status')}")
        if c.get("usage") != "resume":
            gate.err(f"{where}: claim '{cid}' is usage={c.get('usage')} (not allowed on paper)")
        for v in (c.get("values") or []):
            figs_ok.update(figures_in(str(v)))
        figs_ok.update(figures_in(c.get("statement", "")))
    nt = rules.get("number_trace", {})
    for f in figures_in(text):
        if is_ignorable(f, nt.get("ignore_small_integers_below", 13), nt.get("ignore_years", True)):
            continue
        if f not in figs_ok:
            gate.err(f"{where}: figure '{f}' is not in any cited claim ({', '.join(cited) or 'none'})")


# ------------------------------------------------------------------ build
def _write_docx(docx: pathlib.Path, body_xml: str) -> None:
    """Copy the template's Word file and put the body in, with Python's zipfile (no zip tools needed)."""
    import zipfile
    if docx.exists():
        docx.unlink()
    with zipfile.ZipFile(SHELL) as src, zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == "word/document.xml":
                data = data.decode("utf-8").replace("<w:p/>", body_xml, 1).encode("utf-8")
            dst.writestr(info, data)


def _previews(pdf: pathlib.Path, prefix: pathlib.Path, g: "Gate") -> None:
    """Page images for a look at the layout, when poppler's pdftoppm is installed."""
    if not shutil.which("pdftoppm"):
        g.warn("preview: pdftoppm (poppler) not installed, so no page images; open the PDF to check the layout")
        return
    subprocess.run(["pdftoppm", "-png", "-r", "80", str(pdf), str(prefix)], check=True)


def build(spec_path: pathlib.Path, out: pathlib.Path | None, make_pdf=True) -> int:
    spec = load_yaml(spec_path)
    ledger, rules = load_ledger(), load_rules()
    profile = load_yaml(DATA / "profile.yaml")
    if not (profile.get("name") or "").strip():
        print("BUILD FAIL: your profile has no name yet. Add it to career/data/profile.yaml (set up my career does this).")
        return 1
    claims = {c["id"]: c for c in ledger["claims"]}
    roles = ledger.get("roles", [])
    g = Gate()
    cited_all: list[str] = []
    body: list[str] = []
    expected = {"name": profile["name"], "companies": [], "titles": [], "dates": [], "company_lines": []}

    def item(where, node, allow_uncited=False):
        text, cited = node["text"], node.get("claims", []) or []
        if node.get("aim"):          # a stated aim or opinion, not a fact: no claims, and no figures allowed
            if cited:
                g.err(f"{where}: an aim line cannot cite claims; make it a fact line")
            for f in figures_in(text):
                if not is_ignorable(f):
                    g.err(f"{where}: aim line contains figure '{f}'")
            return text
        trace(g, where, text, cited, claims, rules, allow_uncited)
        cited_all.extend(cited)
        return text

    body.append(p_name(profile["name"]))
    body.append(p_headline(spec["headline"]))
    body.append(p_contact(profile["contact_line"]))
    for k, node in enumerate(spec["summary"]):
        body.append(p_summary(item(f"summary[{k}]", node)))

    hiw = spec.get("how_i_work", [])
    lim = rules.get("format", {}).get("how_i_work_lines", {})
    if hiw and not (lim.get("min", 0) <= len(hiw) <= lim.get("max", 99)):
        g.err(f"how_i_work has {len(hiw)} lines; allowed {lim.get('min')}–{lim.get('max')}")
    if hiw:
        body.append(p_section("How I Work"))
        for k, node in enumerate(hiw):
            body.append(p_bullet(node["label"], item(f"how_i_work[{k}] {node['label']}", node, allow_uncited=True)))

    body.append(p_section("Experience"))
    for blk in spec["experience"]:
        co = blk["company"]
        co_roles = [r for r in roles if r["company"] == co]
        if not co_roles:
            g.err(f"experience: no roles in ledger for {co}")
            continue
        shown_name, co_dates = blk.get("display_name", co), span(co_roles)
        body.append(p_company(shown_name, co_dates))
        expected["companies"].append(shown_name)
        expected["dates"].append(co_dates)
        expected["company_lines"].append((shown_name, co_dates))
        if blk.get("subline"):
            body.append(p_subline(item(f"{co} subline", blk["subline"])))
        if blk.get("titles", "auto") == "auto":
            if len(co_roles) == 1:
                body.append(p_title(co_roles[0]["title"]))   # company line already carries the dates
                expected["titles"].append(co_roles[0]["title"])
            for r in sorted(co_roles, key=lambda r: str(r["start"]), reverse=True) if len(co_roles) > 1 else []:
                role_dates = f"{ym(r['start'])} – {ym(r['end'])}"
                body.append(p_title(r["title"], role_dates))
                expected["titles"].append(r["title"])
                expected["dates"].append(role_dates)
        else:
            known = {r["title"] for r in co_roles}
            body.append(p_subline(blk["titles"]))
            expected["titles"].append(blk["titles"])
            if not any(k.split(",")[0] in blk["titles"] for k in known):
                g.warn(f"{co}: condensed titles line matches no ledger title")
        if blk.get("intro"):
            body.append(p_intro(item(f"{co} intro", blk["intro"])))
        bl = blk.get("bullets", [])
        for k, node in enumerate(bl):
            keep = len(bl) <= 3 and k < len(bl) - 1      # short blocks stay on one page
            body.append(p_bullet(node["label"], item(f"{co} bullet {node['label']}", node), keep=keep))

    if spec.get("earlier"):
        er = spec["earlier"]
        body.append(para([run("Earlier", sz=22, b=True), run(er["dates"], sz=19, color=GREY, tab=True)], before=120, tabs=True))
        body.append(p_plain(item("earlier", er)))

    body.append(p_section("Education"))
    for ed in ledger.get("education", []):
        body.append(p_edu(f"{ed['degree']} — {ed['school']}"))

    # ---- render
    out = out or (pathlib.Path(spec.get("out_dir", ".")).expanduser())
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    stem = spec.get("filename", f"{profile['name']} Resume")
    docx = out / f"{stem}.docx"
    _write_docx(docx, "".join(body))

    pdf = out / f"{stem}.pdf"
    pages = None
    soffice = resolve_soffice() if make_pdf else None
    if make_pdf and not soffice:
        g.err("render: LibreOffice isn't installed, so there's no PDF. Install it from libreoffice.org, "
              f"or run again with --no-pdf to keep only the Word file ({docx})")
        make_pdf = False
    if make_pdf:
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out), str(docx)],
                       check=True, capture_output=True)
        try:
            import pypdf
        except ImportError:
            print("BUILD FAIL: the PDF check needs pypdf (pip install pypdf), or run with --no-pdf")
            return 1
        reader = pypdf.PdfReader(str(pdf))
        pages = len(reader.pages)
        maxp = rules.get("format", {}).get("max_pages", 2)
        if pages > maxp:
            g.err(f"render: {pages} pages; max is {maxp}")
        last = (reader.pages[-1].extract_text() or "").strip().splitlines()
        if pages > 1 and len(last) < 8:
            g.warn(f"render: last page has only {len(last)} lines (near-empty page)")
        prev = out / "preview"
        shutil.rmtree(prev, ignore_errors=True)
        prev.mkdir()
        _previews(pdf, prev / "page", g)
        pdf_text, _ = extract_text(pdf)
        parse_check(g, pdf_text, expected)

    # ---- cover note (optional: written when a must-have is a gap)
    cover_pdf = None
    if spec.get("cover_note"):
        cb = [p_name(profile["name"]), p_contact(profile["contact_line"]), p_plain("")]
        words = 0
        for k, node in enumerate(spec["cover_note"]):
            t = item(f"cover_note[{k}]", node, allow_uncited=(k == 0))
            words += len(t.split())
            cb.append(para([run(t, sz=21)], after=160, line=264))
        cb.append(para([run(profile["name"], sz=21)], before=120))
        cw = rules.get("cover_note", {"min_words": 150, "max_words": 250})
        if not (cw["min_words"] <= words <= cw["max_words"]):
            g.err(f"cover note is {words} words; allowed {cw['min_words']}–{cw['max_words']}")
        cstem = spec.get("cover_filename", f"{profile['name']} Cover Note")
        cdocx = out / f"{cstem}.docx"
        _write_docx(cdocx, "".join(cb))
        if make_pdf:
            subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out), str(cdocx)],
                           check=True, capture_output=True)
            cover_pdf = out / f"{cstem}.pdf"
            _previews(cover_pdf, out / "preview" / "cover", g)

    manifest = {
        "built": dt.datetime.now().isoformat(timespec="seconds"),
        "spec": str(spec_path),
        "spec_sha1": hashlib.sha1(spec_path.read_bytes()).hexdigest()[:12],
        "target": spec.get("target"),
        "ledger_version": ledger.get("version"), "ledger_updated": str(ledger.get("updated")),
        "claims_cited": sorted(set(cited_all)),
        "pages": pages, "cover_note": str(cover_pdf) if cover_pdf else None,
        "errors": g.errors, "warnings": g.warnings,
    }
    (out / "build.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"== {spec_path.name}")
    print("\n".join(g.lines) if g.lines else "  clean")
    print(f"BUILD {'FAIL' if g.errors else 'PASS'} {pdf if make_pdf else docx} errors={g.errors} warnings={g.warnings} pages={pages}")
    return 1 if g.errors else 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    out, make_pdf, spec = None, True, None
    it = iter(argv)
    for a in it:
        if a == "--out":
            out = pathlib.Path(next(it))
        elif a == "--no-pdf":
            make_pdf = False
        else:
            spec = pathlib.Path(a)
    return build(spec, out, make_pdf)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
