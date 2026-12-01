"""The site's everyday wording, shared by the section modules so every section reads the same way.

ev(v, es): "about 1 in 5" / "aproximadamente 1 de cada 5", wrapped in the italic everyday span.
versus(v, m, st_name, es): " That is higher than the typical district in X (m)." with the same tolerance as the
main sections (10% of the typical value, at least 0.5 per 100).
"""
from __future__ import annotations

import html

E = html.escape


def _best(v: float) -> tuple[int, int]:
    return min(((k, d) for d in (3, 4, 5, 10) for k in range(1, d)), key=lambda kd: (abs(kd[0] / kd[1] - v / 100), kd[1]))


def everyday(v: float | None, es: bool) -> str:
    if v is None or v != v or v <= 0:
        return ""
    if v < 1:
        return "menos de 1 de cada 100" if es else "fewer than 1 in 100"
    if v >= 95:
        return "casi todos" if es else "nearly all"
    if 45 <= v <= 55:
        return "aproximadamente la mitad" if es else "about half"
    if v <= 34:
        return f"aproximadamente 1 de cada {round(100 / v)}" if es else f"about 1 in {round(100 / v)}"
    k, d = _best(v)
    return f"aproximadamente {k} de cada {d}" if es else f"about {k} in {d}"


def ev(v: float | None, es: bool) -> str:
    """', or about 1 in 5' ready to go before the full stop; empty when there is no everyday version."""
    w = everyday(v, es)
    return f', {"o" if es else "or"} <span class="ev">{w}</span>' if w else ""


def making_sense(head: str, why: str, ask: str, es: bool) -> str:
    """The "Making sense" card at the top of a section: one headline in words, why it matters, and a question a family
    could ask. Every part is built from the section's own figures or from what the law says in general terms."""
    if not head:
        return ""
    lab, w, q = (("Para entender estas cifras", "Por qué importa", "Una pregunta que puede hacer") if es
                 else ("Making sense of this", "Why it matters", "A question you could ask"))
    rows = ""
    if why:
        rows += f'<p><span class="mk-k">{w}.</span> {why}</p>'
    if ask:
        rows += f'<p><span class="mk-k">{q}:</span> <q>{ask}</q></p>'
    return f'<aside class="mk" aria-label="{lab}"><p class="mk-l">{lab}</p><p class="mk-h">{head}</p>{rows}</aside>'


def versus(v: float, m: float | None, st_name: str, es: bool) -> str:
    """The comparison sentence the main sections use, or "" when there is no typical figure."""
    if m is None or m != m:
        return ""
    S = E(st_name)
    if m == 0:
        if v:
            return f" En el distrito típico de {S}, fue 0." if es else f" In the typical district in {S}, it was 0."
        return f" Lo mismo ocurre en el distrito típico de {S}." if es else f" The same is true of the typical district in {S}."
    tol = max(0.1 * abs(m), 0.5)
    if es:
        w = "aproximadamente igual que" if abs(v - m) <= tol else ("más alto que" if v > m else "más bajo que")
        return f' Eso es {w} en el distrito típico de {S} (<span class="med">{m:,.1f}</span>).'
    w = "about the same as" if abs(v - m) <= tol else ("higher than" if v > m else "lower than")
    return f' That is {w} the typical district in {S} (<span class="med">{m:,.1f}</span>).'
