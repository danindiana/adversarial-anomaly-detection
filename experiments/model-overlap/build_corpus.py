#!/usr/bin/env python3
"""Build sentence corpora for the two AI authors of this project.

ChatGPT side: the framework and covariance notes it wrote for each release, plus its two
advertising/Criteo design docs. Claude side: the independent-checks notes, the adfraud and
Criteo READMEs, and the slide text and speaker notes of the showcase deck.

Sentences are split naively on . ! ? and kept if they have 6 to 60 words. Code blocks, tables,
math blocks, headings and link-only lines are dropped. The output is one sentence per line.
"""
import html, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "corpus"

CHATGPT = sorted(ROOT.glob("framework/*.md")) + sorted(ROOT.glob("covariance/*.md"))
CLAUDE = [ROOT / "independent-checks/README.md", ROOT / "adfraud/README.md", ROOT / "adfraud/criteo/README.md"]


def md_text(path: Path) -> str:
    t = path.read_text(encoding="utf-8", errors="ignore")
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"\\\[.*?\\\]|\$\$.*?\$\$", " ", t, flags=re.S)
    keep = []
    for line in t.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "|", "<", "![", ">", "---")):
            continue
        keep.append(s)
    t = " ".join(keep)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    return re.sub(r"[*_`]", "", t)


def html_text(path: Path) -> str:
    t = path.read_text(encoding="utf-8", errors="ignore")
    t = re.sub(r"<svg.*?</svg>", " ", t, flags=re.S)
    t = re.sub(r"<br\s*/?>", ". ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return html.unescape(t)


def sentences(text: str):
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)):
        s = s.strip(" -–•·")
        n = len(s.split())
        if 6 <= n <= 60 and re.search(r"[a-z]{3}", s) and "http" not in s and "doi.org" not in s:
            yield s


def build(paths, name):
    sents = []
    for p in paths:
        txt = html_text(p) if p.suffix == ".html" else md_text(p)
        sents += list(sentences(txt))
    seen, uniq = set(), []
    for s in sents:
        if s.lower() not in seen:
            seen.add(s.lower()); uniq.append(s)
    (OUT / f"{name}.txt").write_text("\n".join(uniq) + "\n", encoding="utf-8")
    print(f"{name}: {len(uniq)} sentences from {len(paths)} files")


if __name__ == "__main__":
    extra_gpt = [Path(a) for a in sys.argv[1:] if not a.endswith(".html")]
    deck = [Path(a) for a in sys.argv[1:] if a.endswith(".html")]
    OUT.mkdir(exist_ok=True)
    build(CHATGPT + extra_gpt, "chatgpt")
    build(CLAUDE + deck, "claude")
    build(CLAUDE, "claude_docs")  # genre check: Claude's written notes only, no slide text
