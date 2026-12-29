"""Amounts the reader can switch between currencies. reader.js repeats show() for the switch."""

from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

SYMBOLS = {"USD": "US$", "SGD": "S$", "CNY": "¥", "MYR": "RM", "EUR": "€", "GBP": "£", "HKD": "HK$", "AUD": "A$"}
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
# Markup and text where an amount must stay as written; an element that already carries its value is redrawn.
SKIP = re.compile(
    r'<!--.*?-->|<(script|style|title|pre|code|textarea)\b.*?</\1>|<small class="rates">.*?</small>'
    r'|(?P<open><(?P<tag>data|tspan) class="money"(?P<attrs>[^>]*)>).*?</(?P=tag)>|<[^>]*>', re.S)


def load(path: Path) -> dict:
    """{"default": "SGD", "date": "2026-12-28", "rates": {"USD": 1, "SGD": 1.3}}: units that buy the same amount."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    rates = spec.get("rates")
    if not isinstance(rates, dict) or len(rates) < 2 or spec.get("default") not in rates:
        raise ValueError(f"{path.name} 要有 rates（至少两种货币）和 default（其中一种）")
    for code, rate in rates.items():
        if code not in SYMBOLS:
            raise ValueError(f"不认识货币 {code}，可选 {'、'.join(SYMBOLS)}")
        if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 < rate < float("inf"):
            raise ValueError(f"{code} 的汇率要是大于 0 的数字")
    try:
        date.fromisoformat(spec.get("date", ""))
    except (TypeError, ValueError):
        raise ValueError(f"{path.name} 要写汇率日期 date，例如 2026-12-28") from None
    return spec


def token(spec: dict) -> re.Pattern:
    symbols = "|".join(re.escape(SYMBOLS[c]) for c in sorted(spec["rates"], key=lambda c: -len(SYMBOLS[c])))
    return re.compile(rf"(?<![A-Za-z])({symbols})({NUMBER})(?:([–-])({NUMBER}))?")


def show(raw: str, source: str, target: str, spec: dict) -> str:
    """The number alone. Converted amounts are rounded: whole from 10 up, two significant digits below."""
    if source == target:
        return raw
    value = float(raw.replace(",", "")) * spec["rates"][target] / spec["rates"][source]
    return f"{int(value + .5):,}" if value >= 10 else f"{value:.2g}"


def convert(text: str, spec: dict, target: str) -> str:
    """Plain text, for the exported slides."""
    codes = {SYMBOLS[c]: c for c in spec["rates"]}

    def swap(m):
        first = SYMBOLS[target] + show(m[2], codes[m[1]], target, spec)
        return first + (m[3] + show(m[4], codes[m[1]], target, spec) if m[3] else "")
    return token(spec).sub(swap, text)


def mark(markup: str, spec: dict) -> str:
    """Wrap every amount in the page and draw it in the default currency."""
    pattern, target = token(spec), spec["default"]
    codes = {SYMBOLS[c]: c for c in spec["rates"]}
    out, start, depth = [], 0, 0

    def wrap(m):
        tag = "tspan" if depth else "data"
        one = lambda raw, bare: (f'<{tag} class="money" value="{raw.replace(",", "")}" data-in="{codes[m[1]]}"{" data-bare" * bare}>'
                                 f'{"" if bare else SYMBOLS[target]}{show(raw, codes[m[1]], target, spec)}</{tag}>')
        return one(m[2], False) + (m[3] + one(m[4], True) if m[3] else "")

    for m in SKIP.finditer(markup):
        out.append(pattern.sub(wrap, markup[start:m.start()]))
        start = m.end()
        if m["open"]:
            attrs = dict(re.findall(r'([\w-]+)(?:="([^"]*)")?', m["attrs"]))
            raw, source = attrs.get("value", ""), attrs.get("data-in")
            if source not in spec["rates"] or not re.fullmatch(r"-?\d+(\.\d+)?", raw):
                raise ValueError(f"金额标记要有 value 数字和 data-in 货币：{m['open']}")
            number = show(raw.lstrip("-"), source, target, spec)
            if source == target:
                number = f"{float(number):,.{len(number.partition('.')[2])}f}"
            out.append(m["open"] + "−" * raw.startswith("-") + ("" if "data-bare" in attrs else SYMBOLS[target])
                       + number + f"</{m['tag']}>")
            continue
        out.append(m[0])
        depth += bool(re.match(r"<svg\b", m[0])) - (m[0] == "</svg>")
    return "".join(out) + pattern.sub(wrap, markup[start:])


def picker(spec: dict) -> str:
    """The currency row in the settings panel."""
    base = next(iter(spec["rates"]))
    per = {code: rate / spec["rates"][base] for code, rate in spec["rates"].items()}
    data = html.escape(json.dumps({c: [SYMBOLS[c], r] for c, r in spec["rates"].items()}, ensure_ascii=False))
    order = sorted(spec["rates"], key=lambda c: c != spec["default"])
    buttons = "".join(f'<button type="button" data-set-currency="{c}" aria-pressed="{str(c == spec["default"]).lower()}">{c}</button>'
                      for c in order)
    line = " = ".join(SYMBOLS[c] + ("1" if c == base else f"{r:,.2f}" if r >= .1 else f"{r:.2g}") for c, r in per.items())
    return (f'<b id="currency-label">货币</b><div id="currency-prefs" class="segmented" role="group" aria-labelledby="currency-label" '
            f'data-default="{spec["default"]}" data-rates="{data}">{buttons}</div>'
            f'<small class="rates"><span>汇率</span> {spec["date"]}<br>{line}</small>')
