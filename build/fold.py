"""Fold the less-used sections of a district page (English and Spanish) behind their own heading.

Chosen by Suman Rath (December 11, 2026). These stay open: the summary, At a glance, Who is served, Where students learn,
Leaving school, Discipline and safety, Districts like this one, and Questions you could ask. Every other section in FOLD
becomes a closed <details> whose <summary> holds the section's own <h2>, so a screen reader still lists the heading
(and announces it as a collapsed button), heading keys still reach it, and Enter opens it. atlas.js opens a folded
section when a link points into it and before printing.
"""
from __future__ import annotations

import re

FOLD = {"s-el", "s-pre", "s-acc", "s-sup", "s-ceis", "s-fund", "s-comm", "s-state", "s-sch", "s-rpt", "s-faq", "s-more"}

_OPEN = re.compile(r'<section\b[^>]*aria-labelledby="([^"]+)"[^>]*>')
_TAG = re.compile(r"<(/?)section\b[^>]*>")


def _close_of(html: str, start: int) -> int:
    """Index of the </section> that closes the <section> beginning at start."""
    depth = 0
    for m in _TAG.finditer(html, start):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return m.start()
    raise ValueError("unclosed <section>")


def fold(html: str) -> str:
    out, pos = [], 0
    for m in _OPEN.finditer(html):
        sid = m.group(1)
        if sid not in FOLD or m.start() < pos:
            continue
        end = _close_of(html, m.start())
        inner = html[m.end():end]
        h = re.search(r'<h2\b[^>]*\bid="%s"[^>]*>.*?</h2>' % re.escape(sid), inner, re.S)
        if not h:
            continue
        out.append(html[pos:m.end()])
        out.append(inner[:h.start()] + '<details class="fold" id="fold-' + sid + '"><summary>' + h.group(0) + "</summary>"
                   + inner[h.end():] + "</details>")
        pos = end
    out.append(html[pos:])
    return "".join(out)
