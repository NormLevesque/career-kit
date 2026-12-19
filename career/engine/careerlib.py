"""Shared helpers for the career kit engine: find the person's files, load the facts and rules, normalize figures.

Where the person's files are, first match wins:
  1. the CAREER_HOME environment variable (a folder that holds data/claims.yaml)
  2. ./career in the folder you run from, when it holds data/claims.yaml
  3. the kit's own career/ folder (blank templates)
Rules: the person's own career/rules/<file> when it exists, otherwise the kit's. Templates always come from the kit.
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess

import yaml

KIT = pathlib.Path(__file__).resolve().parents[1]           # the kit's career/


def _home() -> pathlib.Path:
    env = os.environ.get("CAREER_HOME")
    if env:
        return pathlib.Path(env).expanduser().resolve()
    here = pathlib.Path.cwd() / "career"
    if (here / "data" / "claims.yaml").is_file():
        return here.resolve()
    import sys
    print("NOTE: no career/ folder here, so this is using the kit's blank templates. "
          "Run from the folder that holds your career/ folder, or set CAREER_HOME.", file=sys.stderr)
    return KIT


ROOT = _home()                                              # the person's career/
DATA = ROOT / "data"
RULES = ROOT / "rules"
TEMPLATES = KIT / "templates"


def rules_file(name: str) -> pathlib.Path:
    """The person's own rules file when they have one, otherwise the kit's."""
    own = ROOT / "rules" / name
    return own if own.is_file() else KIT / "rules" / name

def companies(ledger: dict | None = None) -> list[str]:
    """Employers, taken from the ledger's roles (no names hard-coded in the engine)."""
    led = ledger if ledger is not None else load_ledger()
    seen: list[str] = []
    for r in led.get("roles", []):
        if r["company"] not in seen:
            seen.append(r["company"])
    return seen

# $1.4M  ~$9.5M  >$3M  $500K  $12B  +72%  −10%  30M  400K  200+  70
FIGURE_RE = re.compile(
    r"(?<![\w.])[~>+−\-]?\$?\d[\d,]*(?:\.\d+)?\s?(?:[KMB]\b|%|\+)?",
    re.IGNORECASE,
)


def load_yaml(path: pathlib.Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_ledger(path: pathlib.Path | None = None) -> dict:
    return load_yaml(path or DATA / "claims.yaml")


def load_stories(path: pathlib.Path | None = None) -> dict:
    return load_yaml(path or DATA / "stories.yaml")


def load_rules(path: pathlib.Path | None = None) -> dict:
    return load_yaml(path or rules_file("resume-rules.yaml"))


def normalize_figure(tok: str) -> str | None:
    """Normalize a figure token so '$500k', '$500K' and '~$500K' compare equal. Returns None if not a figure."""
    t = tok.strip().replace(",", "").replace(" ", "")
    t = t.lstrip("~>+−-")
    t = t.rstrip("+")
    if not re.search(r"\d", t):
        return None
    return t.lower()


def figures_in(text: str) -> list[str]:
    out = []
    for m in FIGURE_RE.finditer(text):
        n = normalize_figure(m.group(0))
        if n:
            out.append(n)
    return out


def is_ignorable(figure: str, small_below: int = 13, ignore_years: bool = True) -> bool:
    bare = figure.lstrip("$")
    if re.fullmatch(r"\d+", bare):
        v = int(bare)
        if figure.startswith("$"):
            return False
        if v < small_below:
            return True
        if ignore_years and 1900 <= v <= 2100:
            return True
    return False


def extract_text(path: pathlib.Path) -> tuple[str, int | None]:
    """Return (text, page_count). Supports .pdf, .docx, .txt, .md."""
    if path.suffix.lower() == ".pdf":
        pages = None
        try:
            import pypdf  # type: ignore
            reader = pypdf.PdfReader(str(path))
            pages = len(reader.pages)
        except Exception:
            pass
        try:
            txt = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
        except Exception:
            import pypdf  # type: ignore
            reader = pypdf.PdfReader(str(path))
            txt = "\n".join((p.extract_text() or "") for p in reader.pages)
        return txt, pages
    if path.suffix.lower() == ".docx":
        import zipfile
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        xml = re.sub(r"</w:p>", "\n", xml)
        xml = re.sub(r"<w:tab/>", "   ", xml)
        txt = re.sub(r"<[^>]+>", "", xml)
        for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'")):
            txt = txt.replace(a, b)
        return txt, None
    return path.read_text(encoding="utf-8"), None


def claim_figures(ledger: dict) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Map normalized figure -> claim ids, split into (allowed, forbidden).
    allowed: active claims usable on paper. forbidden: retired or usage=never."""
    allowed: dict[str, set[str]] = {}
    forbidden: dict[str, set[str]] = {}
    for c in ledger.get("claims", []):
        figs = set()
        for v in c.get("values", []) or []:
            figs.update(figures_in(str(v)))
        figs.update(figures_in(c.get("statement", "")))
        usable = c.get("status") == "active" and c.get("usage") == "resume"
        dead = c.get("status") == "retired" or c.get("usage") == "never"
        for f in figs:
            if usable:
                allowed.setdefault(f, set()).add(c["id"])
            elif dead:
                forbidden.setdefault(f, set()).add(c["id"])
    return allowed, forbidden
