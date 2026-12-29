#!/usr/bin/env python3
"""Turn a condensed deck (JSON) into slides: HTML for the presenter view and an editable .pptx.

One layout pass places every element on a 1280 x 720 canvas. Both renderers draw that same list,
so the presenter view shows what the exported file contains.

Usage (assemble.py --slides runs this for you), one .pptx per look:
    uv run --with python-pptx==1.0.2 python slides.py deck.json out-dir
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

import money

W, H = 1280, 720
LEFT, TOP, WIDTH, HEIGHT = 56, 168, 1168, 464
LEADING = 1.4
ARROWS = ("→", "↓", "↑", "←")  # drawn with the Chinese face, whose arrows fill the box
CROWDED = 120  # body text per page, in Chinese characters
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif")

# The reader switches between these; every deck is laid out once per look. `hues` colour panels side by side,
# `fonts` are the PowerPoint faces: latin and Chinese for text, then for titles. The web faces are in theme.css.
SANS = ("Arial", "Microsoft YaHei") * 2
LOOKS = {
    "menu": dict(bg="#eef3ee", surface="#dbe7df", line="#b5c8bc", ink="#12312a", ink2="#2f4a42", dim="#55695f",
                 accent="#0b5d47", tint="#ffc53d", on_accent="#ffffff", hues=("#0b5d47",) * 3, fonts=SANS),
    "line": dict(bg="#ffffff", surface="#edf2f9", line="#ccd6e4", ink="#17233c", ink2="#44526b", dim="#5a6780",
                 accent="#0a62d0", tint="#dbe9fd", on_accent="#ffffff", hues=("#0a62d0", "#00805a", "#b36b00"), fonts=SANS),
    "claude": dict(bg="#faf7f0", surface="#f1ebde", line="#d8cdb9", ink="#2b2622", ink2="#574e45", dim="#74695c",
                   accent="#b8532f", tint="#f7dfd2", on_accent="#ffffff", hues=("#b8532f",) * 3,
                   fonts=("Arial", "Microsoft YaHei", "Georgia", "SimSun")),
    "terminal": dict(bg="#1f1e1c", surface="#33312d", line="#5a554c", ink="#f5f1e8", ink2="#cbc5b8", dim="#a9a397",
                     accent="#e08a68", tint="#40291f", on_accent="#1f1e1c", hues=("#9ccb8b", "#e6b45c", "#8fbce0"),
                     fonts=("Consolas", "Microsoft YaHei") * 2),
}
C = {}


def use(look):
    """Build and render with this look until the next call."""
    C.clear()
    C.update(LOOKS[look], look=look)


use("terminal")


class DeckError(ValueError):
    pass


# ---------- text measuring ----------

def em(char: str) -> float:
    if unicodedata.east_asian_width(char) in "WFA":
        return 1.0
    if char in "“”‘’…—":  # may be drawn full width
        return 1.0
    if C["look"] == "terminal":  # monospaced
        return 0.61
    return 0.92 if char in "MWmw@%" else 0.74 if char.isupper() else 0.61


def line_count(text: str, size: float, width: float) -> int:
    limit = width / size / 1.03
    count, used = 1, 0.0
    for token in re.findall(r"[\u2e80-\uffff]|[^\s\u2e80-\uffff]+|\s+", text):
        wide = sum(map(em, token))
        if used and used + wide > limit:
            count, used = count + 1, 0.0
            if token.isspace():
                continue
        while wide > limit:
            count, wide = count + 1, wide - limit
        used += wide
    return count


def para_height(paras, size, width, leading=LEADING):
    """Paragraphs are (text, bold, color). The gap between paragraphs is 0.35 em."""
    lines = sum(line_count(p[0], size, width) for p in paras)
    return lines * size * leading + (len(paras) - 1) * size * 0.35


def headline(paras, width, height, sizes, where, leading):
    """The largest size that keeps a big title on one line, or else the largest that fits."""
    single = [s for s in sizes if line_count(paras[0][0], s, width) == 1]
    return single[0] if single else fit([(paras, width, height)], sizes, where, leading)


def fit(boxes, sizes, where, leading=LEADING):
    """Largest size at which every (paras, width, height) box fits. Too much text is an error."""
    for size in sizes:
        if all(para_height(p, size, w, leading) <= h for p, w, h in boxes):
            return size
    raise DeckError(f"{where}：文字太多，放不下。请删减，或拆成两页")


# ---------- elements ----------

def text(x, y, w, h, paras, size, tag="p", align="left", anchor="top", leading=LEADING):
    return dict(kind="text", x=x, y=y, w=w, h=h, paras=paras, size=size, tag=tag,
                align=align, anchor=anchor, leading=leading)


def rect(x, y, w, h, fill, radius=0, line=None):
    return dict(kind="rect", x=x, y=y, w=w, h=h, fill=fill, radius=radius, line=line)


def board(x, y, w, h, fill, edge=None, radius=16):
    """A panel. In the menu look it hangs from the title rule, see hangers()."""
    menu = C["look"] == "menu"
    return dict(rect(x, y, w, h, fill, 6 if menu else radius, edge), hung=menu)


def hangers(boards):
    return [rect(x, 138, 6, e["y"] - 138, C["ink"]) for e in boards for x in (e["x"] + 36, e["x"] + e["w"] - 42)]


def heading(paras, size):
    """The title of a normal page, and the line or box that carries it."""
    if C["look"] == "terminal":
        return [rect(LEFT, 44, WIDTH, 92, C["surface"], 14), mark(LEFT + 28, 44, 40, 92, ">", 42, C["accent"]),
                text(LEFT + 80, 48, 1060, 84, paras, size, "h2", anchor="middle", leading=1.25)]
    rule = {"menu": [rect(LEFT, 132, WIDTH, 8, C["ink"])], "claude": [rect(LEFT, 134, WIDTH, 2, C["line"])],
            "line": [rect(LEFT, 132, WIDTH, 6, C["accent"], 3), rect(1200, 123, 24, 24, C["bg"], 12, C["accent"])]}
    return [*rule[C["look"]], text(LEFT, 44, WIDTH, 84, paras, size, "h2", anchor="middle", leading=1.25)]


def mark(x, y, w, h, char, size, color, align="left", leading=1):
    """A decorative sign that screen readers skip."""
    return dict(text(x, y, w, h, [(char, True, color)], size, align=align, anchor="middle", leading=leading), quiet=True)


# ---------- reading the deck ----------

def clean(value, where, field):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool) or not str(value).strip():
        raise DeckError(f"{where}：缺少文字 {field}")
    return " ".join(str(value).split())


def items_of(slide, field, low, high, where):
    items = slide.get(field)
    if not isinstance(items, list) or not low <= len(items) <= high:
        raise DeckError(f"{where}：{field} 需要 {low}–{high} 项")
    return items


def pairs(slide, low, high, where):
    out = []
    for item in items_of(slide, "items", low, high, where):
        if not isinstance(item, dict):
            raise DeckError(f"{where}：items 的每一项都要写 title 和 text")
        body = item.get("text")
        body = body if isinstance(body, list) and body else [body]
        out.append((clean(item.get("title"), where, "title"), [clean(b, where, "text") for b in body]))
    return out


def is_key(slide, i):
    """The item marked "key": true is the one to remember."""
    return isinstance(slide["items"][i], dict) and slide["items"][i].get("key") is True


def picture(slide, base, where, x, y, w, h):
    # "{look}" in the name picks a version drawn in this look's colours
    path = (base / clean(slide.get("image"), where, "image").replace("{look}", C["look"])).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
        raise DeckError(f"{where}：图片要放在 {base} 内，格式为 PNG、JPEG 或 GIF：{path.name}")
    return dict(kind="image", x=x, y=y, w=w, h=h, path=path, alt=clean(slide.get("alt"), where, "alt（图片说明）"))


# ---------- layouts: each returns its body elements ----------

def cover(s, where):
    agenda = [clean(i, where, "items") for i in items_of(s, "items", 2, 6, where)] if "items" in s else []
    width = 700 if agenda else 1040
    look, on_board = C["look"], C["look"] == "menu"
    title = [(clean(s.get("title"), where, "title"), True, C["on_accent" if on_board else "ink"])]
    size = headline(title, width, 270, (80, 72, 64, 56, 50), where, 1.25)
    out = {"menu": [rect(LEFT, 56, WIDTH, 608, C["accent"], 8)], "line": [],
           "claude": [rect(104, 128, 72, 6, C["accent"])],
           "terminal": [rect(LEFT, 56, WIDTH, 608, C["bg"], 20, C["accent"]),
                        mark(104, 100, 40, 56, ">", 48, C["accent"]), rect(148, 104, 26, 48, C["accent"])]}[look]
    out.append(text(104, 176, width, 270, title, size, "h2", anchor="bottom", leading=1.25))
    if s.get("subtitle"):
        sub = [(clean(s["subtitle"], where, "subtitle"), False, C["on_accent" if on_board else "ink2"])]
        out.append(text(104, 470, width, 130, sub, fit([(sub, width, 130)], (32, 30, 28, 26), where)))
    if agenda:
        step = 480 / len(agenda)
        rows = [([(t, False, C["ink"])], 284, step - 12) for t in agenda]
        size = fit(rows, (28, 26, 24, 22), where, 1.3)
        first = 120 + (step - 12) / 2
        out.append(rect(824, 56, 400, 608, C["tint"], 8) if on_board else
                   rect(886, first, 8, step * (len(agenda) - 1), C["accent"]) if look == "line" else
                   rect(836, 58, 2, 604, C["line"]))
        for i, (paras, w, h) in enumerate(rows):
            y = 120 + i * step
            out += [rect(876, first + i * step - 14, 28, 28, C["bg"], 14, C["accent"]) if look == "line" else
                    mark(872, y, 40, h, str(i + 1), size, C["ink" if on_board else "accent"]),
                    text(916, y, w, h, paras, size, anchor="middle", leading=1.3)]
    return out


def statement(s, where):
    title = [(clean(s.get("title"), where, "title"), True, C["on_accent"])]
    size = headline(title, 1040, 300, (88, 80, 72, 64, 56, 48), where, 1.25)
    out = [rect(0, 0, W, H, C["accent"]), text(104, 150, 1072, 300, title, size, "h2", anchor="bottom", leading=1.25)]
    if C["look"] == "terminal":
        out.append(mark(104, 60, 60, 72, ">", 64, C["on_accent"]))
    if s.get("subtitle"):
        sub = [(clean(s["subtitle"], where, "subtitle"), False, C["on_accent"])]
        out.append(text(104, 480, 1000, 130, sub, fit([(sub, 1000, 130)], (34, 32, 30, 28), where)))
    return out


def points(s, where, base):
    raw = items_of(s, "items", 1, 6, where)
    titled = [isinstance(i, dict) for i in raw]
    if any(titled) and not all(titled):
        raise DeckError(f"{where}：items 要么全是文字，要么全写成 title 加 text")
    rows = pairs(s, 1, 6, where) if titled[0] else [(None, [clean(i, where, "items")]) for i in raw]
    out, width, indent = [], WIDTH, 52
    if s.get("image"):
        out.append(picture(s, base, where, 764, TOP, 460, HEIGHT))
        width = 668
    step = min(HEIGHT / len(rows), 150)
    split = titled[0] and not s.get("image")
    if split:
        heads = [([(t, True, C["ink"])], 280, step - 16) for t, _ in rows]
        bodies = [([(b, False, C["ink2"]) for b in body], width - indent - 320, step - 16) for _, body in rows]
        size = fit(heads + bodies, (34, 32, 30, 28, 26, 24), where)
    else:
        bodies = [(([(t, True, C["ink"])] if t else []) + [(b, False, C["ink2"] if t else C["ink"]) for b in body],
                   width - indent, step - 16) for t, body in rows]
        size = fit(bodies, (36, 34, 32, 30, 28, 26, 24), where)
    for i, (paras, w, h) in enumerate(bodies):
        y = TOP + i * step
        if is_key(s, i):
            out.append(rect(LEFT, y + 2, width, step - 4, C["tint"], 12))
        elif i and not is_key(s, i - 1):
            out.append(rect(LEFT, y - 0.5, width, 1, C["line"]))
        out.append(rect(LEFT + 18, y + step / 2 - 7, 14, 14, C["accent"] if is_key(s, i) else C["hues"][0], 7))
        if split:
            out.append(text(LEFT + indent, y + 8, 280, h, heads[i][0], size, "h3", anchor="middle"))
        out.append(text(LEFT + indent + (304 if split else 0), y + 8, w, h, paras, size, anchor="middle"))
    return out


def paint(i, key, side_by_side):
    """Fill, edge, heading and text colour of one panel. `side_by_side` is compare, otherwise steps."""
    look = C["look"]
    if look == "menu":
        fill = C["tint"] if (i == 0 if side_by_side else key) else "#ffffff"
        if side_by_side and key:
            return C["accent"], None, C["on_accent"], C["on_accent"]
        return fill, None, C["ink"], C["ink"]
    if look == "line":
        if side_by_side:
            return C["tint" if key else "surface"], None, C["hues"][i], C["ink2"]
        return C["bg"], None, C["accent" if key else "ink"], C["ink2"]
    head = C["hues"][i] if side_by_side else C["ink"]
    plain, edge = ("#ffffff", C["line"]) if look == "claude" else (C["bg"], head if side_by_side else C["line"])
    return C["tint"] if key else plain, C["accent"] if key else edge, head, C["ink2"]


def panels(s, where, rows, gap, pad, sizes, room, side_by_side, top, limit=HEIGHT):
    """Equal boxes: a heading and lines of text, starting `top` below the edge of the box."""
    colors = [paint(i, is_key(s, i), side_by_side) for i in range(len(rows))]
    w = (WIDTH - gap * (len(rows) - 1)) / len(rows)
    inner = w - 2 * pad
    heads = [([(t, True, colors[i][2])], inner, 84) for i, (t, _) in enumerate(rows)]
    bodies = [([(b, False, colors[i][3]) for b in body], inner, room) for i, (_, body) in enumerate(rows)]
    head_size = fit(heads, (38, 36, 34, 32, 30, 28, 26, 24, 22), where, 1.3)
    size = fit(bodies, sizes, where)
    head_h = max(para_height(p, head_size, inner, 1.3) for p, _, _ in heads)
    body_h = max(para_height(p, size, inner) for p, _, _ in bodies)
    height = min(limit, max(360, top + head_h + 14 + body_h + pad))
    out = []
    for i in range(len(rows)):
        x, (fill, edge, _, _) = LEFT + i * (w + gap), colors[i]
        out.append(board(x, TOP, w, height, fill, edge, 16))
        if C["look"] == "line" and side_by_side:
            out.append(rect(x, TOP, w, 8, C["hues"][i]))
        out += [
                text(x + pad, TOP + top, inner, head_h, heads[i][0], head_size, "h3", leading=1.3),
                text(x + pad, TOP + top + head_h + 14, inner, body_h, bodies[i][0], size)]
    return out, w, height


def steps(s, where):
    rows = pairs(s, 2, 5, where)
    gap, back = 40, "loop" in s
    out, w, height = panels(s, where, rows, gap, 22, (30, 28, 26, 24, 22), 150 if back else 210,
                            False, 116, HEIGHT - 76 if back else HEIGHT)
    stations = C["look"] == "line"
    if stations:
        out.append(rect(LEFT + 52, TOP + 54, (len(rows) - 1) * (w + gap), 8, C["accent"]))
    for i in range(len(rows)):
        x = LEFT + i * (w + gap)
        if stations:
            key = is_key(s, i)
            out += [rect(x + 22, TOP + 28, 60, 60, C["accent" if key else "bg"], 30, C["accent"]),
                    mark(x + 22, TOP + 28, 60, 60, str(i + 1), 32, C["on_accent" if key else "accent"], align="center")]
            continue
        out.append(mark(x + 22, TOP + 26, 80, 64, str(i + 1), 54, C["ink" if C["look"] == "menu" else "accent"]))
        if i:
            out.append(mark(x - gap, TOP + height / 2 - 20, gap, 40, "→", 34, C["accent"], align="center"))
    if back:  # a line from the last box back to the first
        first, last, y = LEFT + w / 2, LEFT + WIDTH - w / 2, TOP + height + 50
        label = [(clean(s["loop"], where, "loop"), False, C["ink"])]
        size = fit([(label, 560, 40)], (26, 24, 22, 20), where, 1.25)
        wide = min(600, sum(map(em, label[0][0])) * size * 1.06 + 40)
        out += [rect(last - 1, TOP + height, 3, 50, C["accent"]), rect(first - 1, y - 2, last - first + 3, 3, C["accent"]),
                rect(first - 1, TOP + height + 14, 3, 36, C["accent"]),
                mark(first - 20, TOP + height - 1, 40, 36, "↑", 34, C["accent"], align="center"),
                rect((W - wide) / 2, y - 20, wide, 40, C["bg"]),
                text((W - wide) / 2, y - 20, wide, 40, label, size, align="center", anchor="middle", leading=1.25)]
    return out


def layers(s, where):
    """A system picture: layers from top to bottom, what each hands down, and an optional way back."""
    rows = pairs(s, 2, 5, where)
    side = 212 if "loop" in s else 0
    gap, wide = 46, WIDTH - side
    h = min(124, (HEIGHT - gap * (len(rows) - 1)) / len(rows))
    heads = [([(t, True, C["ink"])], 210, h - 8) for t, _ in rows]
    chips = []
    for _, body in rows:
        if len(body) > 5:
            raise DeckError(f"{where}：每层最多 5 个部分")
        w = (wide - 262 - 12 * (len(body) - 1)) / len(body)
        chips.append([([(b, False, C["ink"])], w - 20, h - 24) for b in body])
    head_size = fit(heads, (30, 28, 26, 24, 22), where, 1.2)
    size = fit([c for row in chips for c in row], (26, 24, 22, 20), where, 1.2)
    fill, edge, chip, radius, chip_radius = {
        "menu": ("#ffffff", None, C["surface"], 6, 4), "line": (C["surface"], None, "#ffffff", 30, 24),
        "claude": ("#ffffff", C["line"], C["surface"], 14, 8), "terminal": (C["bg"], C["line"], C["surface"], 14, 10),
    }[C["look"]]
    out = []
    for i, row in enumerate(chips):
        y, key = TOP + i * (h + gap), is_key(s, i)
        out += [rect(LEFT, y, wide, h, C["tint"] if key else fill, radius, C["accent"] if key and edge else edge),
                text(LEFT + 24, y + 4, 210, h - 8, heads[i][0], head_size, "h3", anchor="middle", leading=1.2)]
        for j, (paras, w, room) in enumerate(row):
            x = LEFT + 250 + j * (w + 32)
            out += [rect(x, y + 10, w + 20, h - 20, "#ffffff" if key and C["look"] == "menu" else chip, chip_radius),
                    text(x + 10, y + 12, w, room, paras, size, align="center", anchor="middle", leading=1.2)]
        if i + 1 < len(rows):
            out.append(mark(LEFT + 100, y + h, 44, gap, "↓", 32, C["accent"], align="center"))
            if s["items"][i].get("then"):
                label = [(clean(s["items"][i]["then"], where, "then"), False, C["ink2"])]
                out.append(text(LEFT + 250, y + h + 6, wide - 262, 34, label,
                                fit([(label, wide - 262, 34)], (22, 20, 19), where, 1.25), anchor="middle", leading=1.25))
    if side:  # out of the bottom layer, up the right edge, into the top one
        x, top, bottom = LEFT + wide + 104, TOP + h / 2, TOP + (len(rows) - 1) * (h + gap) + h / 2
        label = [(clean(s["loop"], where, "loop"), False, C["ink"])]
        size = fit([(label, 180, 150)], (24, 22, 20), where, 1.3)
        tall = para_height(label, size, 180, 1.3) + 16
        out += [rect(LEFT + wide, bottom - 1, 105, 3, C["accent"]), rect(x, top, 3, bottom - top, C["accent"]),
                rect(LEFT + wide + 14, top - 1, 92, 3, C["accent"]),
                mark(LEFT + wide + 2, top - 20, 34, 40, "←", 34, C["accent"]),
                rect(LEFT + wide + 20, (top + bottom - tall) / 2, 192, tall, C["bg"]),
                text(LEFT + wide + 26, (top + bottom - tall) / 2, 180, tall, label, size, align="center", anchor="middle", leading=1.3)]
    return out


def team(s, where):
    """Who does what in one system: a shared source on top, 2-4 roles handing work on, and the steps
    every result goes through below. Each role card holds its tasks and, set apart, its duty."""
    look, line = C["look"], C["accent"]
    fill, edge, chip, radius = {"menu": ("#ffffff", None, C["surface"], 6), "line": (C["surface"], None, "#ffffff", 14),
                                "claude": ("#ffffff", C["line"], C["surface"], 12), "terminal": (C["bg"], C["line"], C["surface"], 12)}[look]
    roles, below = pairs(s, 2, 4, where), items_of(s, "bottom", 1, 2, where)
    side = 156 if "loop" in s else 0
    wide, n, top, bar_h, drop = WIDTH - side, len(roles), TOP - 14, 48, 38
    gap = 72 if any(i.get("then") for i in s["items"]) else 24
    w, h = (wide - gap * (n - 1)) / n, 490 - (bar_h + drop) * (1 + len(below))
    out = []

    def label(value, field, x, y, room, align="left"):
        paras = [(clean(value, where, field), True, C["ink"])]
        return text(x, y, room, 28, paras, fit([(paras, room, 28)], (20, 19, 18, 17, 16), where, 1.25), align=align, anchor="middle", leading=1.25)

    def bar(item, field, y):
        if not isinstance(item, dict):
            raise DeckError(f"{where}：{field} 要写 title 和 text")
        parts = [clean(v, where, field) for v in items_of(item, "text", 1, 5, f"{where} {field}")]
        name, key = [(clean(item.get("title"), where, field), True, C["ink"])], item.get("key") is True
        out.extend([rect(LEFT, y, wide, bar_h, C["tint"] if key else fill, radius, line if key and edge else edge),
                    text(LEFT + 18, y + 4, 170, bar_h - 8, name, fit([(name, 170, bar_h - 8)], (26, 24, 22, 20, 18), where, 1.2), "h3", anchor="middle", leading=1.2)])
        room = (wide - 210 - 10 * (len(parts) - 1)) / len(parts)
        cells = [([(p, False, C["ink"])], room - 12, bar_h - 16) for p in parts]
        size = fit(cells, (21, 20, 19, 18, 17), where, 1.2)
        for i, (paras, cell, tall) in enumerate(cells):
            x = LEFT + 200 + i * (room + 10)
            out.extend([rect(x, y + 7, room, bar_h - 14, "#ffffff" if key and look == "menu" else chip, 4 if look == "menu" else 9),
                        text(x + 6, y + 8, cell, tall, paras, size, align="center", anchor="middle", leading=1.2)])

    down = lambda x, y: mark(x - 20, y + 1, 40, drop - 2, "↓", 30, line, align="center")
    middle = lambda i: LEFT + i * (w + gap) + w / 2
    top_bar = s.get("top")
    bar(top_bar, "top", top)
    y = top + bar_h + drop
    duties = [[(clean(i.get("duty"), where, "duty"), True, C["ink"])] for i in s["items"]]
    titles = [[(t, True, line)] for t, _ in roles]
    tasks = [[(b, False, C["ink2"]) for b in body] for _, body in roles]
    duty_h = 62
    title_size = fit([(p, w - 24, 34) for p in titles], (28, 26, 24, 22, 20), where, 1.2)
    size = fit([(p, w - 24, h - duty_h - 58) for p in tasks], (22, 21, 20, 19, 18, 17), where, 1.25)
    duty_size = fit([(p, w - 32, duty_h - 10) for p in duties], (20, 19, 18, 17, 16), where, 1.25)
    for i in range(n):
        x = LEFT + i * (w + gap)
        out += [rect(x, y, w, h, fill, radius, edge), text(x + 12, y + 8, w - 24, 34, titles[i], title_size, "h3", anchor="middle", leading=1.2),
                text(x + 12, y + 46, w - 24, h - duty_h - 58, tasks[i], size, leading=1.25),
                rect(x + 6, y + h - duty_h - 6, w - 12, duty_h, C["tint"], 4 if look == "menu" else 9),
                text(x + 16, y + h - duty_h - 1, w - 32, duty_h - 10, duties[i], duty_size, anchor="middle", leading=1.25),
                down(middle(i), y - drop), down(middle(i), y + h)]
        if i + 1 < n and s["items"][i].get("then"):
            out += [label(s["items"][i]["then"], "then", x + w + 2, y + h / 2 - 48, gap - 4, "center"),
                    mark(x + w, y + h / 2 - 22, gap, 40, "→", 34, line, align="center")]
    if top_bar.get("then"):
        out.append(label(top_bar["then"], "then", middle(0) + 20, y - drop + 5, w / 2 + gap))
    y += h + drop
    if s.get("then"):
        out.append(label(s["then"], "then", middle(0) + 20, y - drop + 5, w / 2 + gap))
    for i, item in enumerate(below):
        bar(item, "bottom", y)
        y += bar_h + drop
        if i + 1 < len(below):
            out.append(down(middle(0), y - drop))
            if item.get("then"):
                out.append(label(item["then"], "then", middle(0) + 20, y - drop + 5, 600))
    if side:  # out of the last bar, up the right edge, into the shared source
        x, high, low = LEFT + wide + 76, top + bar_h / 2, y - drop - bar_h / 2
        words = [(clean(s["loop"], where, "loop"), True, C["ink"])]
        loop_size = fit([(words, 136, 190)], (22, 21, 20, 19, 18), where, 1.3)
        tall = para_height(words, loop_size, 136, 1.3) + 20
        out += [rect(LEFT + wide, low - 1, 77, 3, line), rect(x, high, 3, low - high, line), rect(LEFT + wide + 14, high - 1, 64, 3, line),
                mark(LEFT + wide + 2, high - 20, 34, 40, "←", 34, line), rect(LEFT + wide + 8, (high + low - tall) / 2, 148, tall, C["bg"]),
                text(LEFT + wide + 14, (high + low - tall) / 2, 136, tall, words, loop_size, align="center", anchor="middle", leading=1.3)]
    return out


def handoff(s, where, base):
    """Who hands what to whom: a picture of what each role makes, then what it does, answers for and leaves to a person."""
    items, gap = items_of(s, "items", 2, 4, where), 60
    if not all(isinstance(i, dict) for i in items):
        raise DeckError(f"{where}：items 的每一项都要写 title、text、by、image 和 alt")
    unit = (WIDTH - gap * (len(items) - 1)) / sum(400 / 232 if i.get("wide") is True else 1 for i in items)
    tall, top, on_ink = min(unit * 176 / 232, 174), TOP - 12, C["bg"]
    field = lambda i, name, bold=False: [(clean(i.get(name), where, name), bold, C["ink2" if name in ("text", "by") else "ink"])]
    cols, x = [], LEFT
    for i in items:
        w = unit * (400 / 232 if i.get("wide") is True else 1)
        cols.append((i, x, w))
        x += w + gap
    size = {n: fit([(field(i, n, n in ("title", "duty")), w - inset, h) for i, _, w in cols if n in i or n != "duty"] or [([], 1, 1)],
                   sizes, where, 1.25)
            for n, inset, h, sizes in (("title", 0, 38, (28, 26, 24, 22, 20)), ("text", 0, 82, (23, 22, 21, 20, 19, 18, 17)),
                                       ("by", 36, 56, (21, 20, 19, 18, 17)), ("duty", 20, 46, (20, 19, 18, 17, 16)))}
    duty_h = 62 if any("duty" in i for i in items) else 0
    out, labels = [], []
    for i, x, w in cols:
        y = top + tall + 8
        out += [picture(i, base, where, x, top, w, tall), text(x, y, w, 38, field(i, "title", True), size["title"], "h3", anchor="middle", leading=1.25),
                text(x, y + 42, w, 82, field(i, "text"), size["text"], leading=1.25)]
        y += 42 + 88
        if "duty" in i:
            out += [rect(x, y, w, 52, C["tint"], 6), text(x + 10, y + 3, w - 20, 46, field(i, "duty", True), size["duty"], anchor="middle", leading=1.25)]
        y += duty_h
        out += [rect(x, y + 1, 27, 27, C["ink"], 13.5), rect(x + 9.500, y + 6, 8, 8, on_ink, 4), rect(x + 6.500, y + 15.500, 14, 7, on_ink, 3.500),
                text(x + 36, y + 1, w - 36, 56, field(i, "by"), size["by"], leading=1.25)]
        if i.get("then") and i is not items[-1]:
            words = [(clean(i["then"], where, "then"), True, on_ink)]
            wide = min(sum(em(c) for c in words[0][0]) * 18.5 + 41, gap + 50)
            then = fit([(words, wide - 34, 26)], (19, 18, 17, 16), where, 1.25)
            left = x + w + gap / 2 - wide / 2
            labels += [rect(left, top + tall / 2 - 17, wide, 34, C["ink"], 17),
                       text(left + 12, top + tall / 2 - 13, wide - 34, 26, words, then, anchor="middle", leading=1.25),
                       mark(left + wide - 27, top + tall / 2 - 13, 22, 26, "→", 18, on_ink)]
    out += labels
    if "loop" in s:  # from the audience on the right back to the source on the left
        loop, y = s["loop"] if isinstance(s["loop"], dict) else {}, TOP + HEIGHT - 32
        ends = [[(clean(loop.get(k), where, f"loop {k}"), True, C["ink"])] for k in ("to", "from")]
        words = [(clean(loop.get("text"), where, "loop text"), False, C["ink2"])]
        end = 190
        small = fit([(e, end - 24, 32) for e in ends], (21, 20, 19, 18, 17), where, 1.25)
        room = min(sum(em(c) for c in words[0][0]) * 20 + 30, WIDTH - 2 * end - 150)
        middle = LEFT + (WIDTH - room) / 2
        out += [rect(LEFT + end + 30, y + 19, WIDTH - 2 * end - 42, 3, C["accent"]), mark(LEFT + end + 4, y, 34, 40, "←", 32, C["accent"]),
                rect(middle, y, room, 40, C["bg"]),
                text(middle, y, room, 40, words, fit([(words, room, 40)], (20, 19, 18, 17), where, 1.25), align="center", anchor="middle", leading=1.25)]
        for paras, x in zip(ends, (LEFT, LEFT + WIDTH - end)):
            out += [rect(x, y, end, 40, C["bg"], 20, C["ink2"]), text(x + 12, y + 4, end - 24, 32, paras, small, align="center", anchor="middle", leading=1.25)]
    return out


def timeline(s, where):
    """Rows of bars over named stages: what runs when, and what overlaps."""
    columns = [clean(v, where, "columns") for v in items_of(s, "columns", 2, 6, where)]
    rows, n = pairs(s, 2, 7, where), len(columns)
    spans = [(i.get("from"), i.get("to")) for i in s["items"]]
    if not all(type(a) is int and type(b) is int and 1 <= a <= b <= n for a, b in spans):
        raise DeckError(f"{where}：from 和 to 要写 1 到 {n} 的阶段序号")
    side, head = 236, 64
    w, step = (WIDTH - side) / n, min((HEIGHT - head) / len(rows), 84)
    tops = [([(c, True, C["accent"])], w - 16, head - 8) for c in columns]
    labels = [([(t, True, C["ink"])], side - 16, step - 8) for t, _ in rows]
    inside = [([(" ".join(body), False, C["on_accent"] if is_key(s, i) else C["ink"])], (b - a + 1) * w - 28, step - 16)
              for i, ((_, body), (a, b)) in enumerate(zip(rows, spans))]
    top_size = fit(tops, (26, 24, 22, 20), where, 1.2)
    size = fit(labels + inside, (28, 26, 24, 22, 20), where, 1.2)
    out = []
    for i, (paras, wide, h) in enumerate(tops):
        x = LEFT + side + i * w
        out += [rect(x, TOP, 1, head + step * len(rows), C["line"]), text(x + 10, TOP, wide, h, paras, top_size, anchor="middle", leading=1.2)]
    for i, (a, b) in enumerate(spans):
        y = TOP + head + i * step
        out += [rect(LEFT, y, WIDTH, 1, C["line"]),
                text(LEFT, y + 4, side - 16, step - 8, labels[i][0], size, "h3", anchor="middle", leading=1.2),
                rect(LEFT + side + (a - 1) * w + 5, y + 7, (b - a + 1) * w - 9, step - 13, C["accent"] if is_key(s, i) else C["surface"], 8),
                text(LEFT + side + (a - 1) * w + 14, y + 8, inside[i][1], step - 16, inside[i][0], size, anchor="middle", leading=1.2)]
    return out


def compare(s, where):
    return panels(s, where, pairs(s, 2, 3, where), 28, 32, (34, 32, 30, 28, 26, 24, 22), 320, True, 30)[0]


def table(s, where):
    columns = [clean(v, where, "columns") for v in items_of(s, "columns", 2, 5, where)]
    rows = []
    for row in items_of(s, "rows", 1, 7, where):
        if not isinstance(row, list) or len(row) != len(columns):
            raise DeckError(f"{where}：每一行都要有 {len(columns)} 格")
        rows.append([clean(v, where, "rows") for v in row])
    longest = [max(sum(map(em, r[i])) for r in [columns] + rows) * (1 if i else 1.15) for i in range(len(columns))]  # the first column is bold
    share = [min(max(n, 5), 20) for n in longest]
    widths = [32 + (WIDTH - 32 * len(columns)) * n / sum(share) for n in share]  # 32 is the padding of a cell
    for size, pad in ((32, 40), (30, 34), (28, 30), (26, 26), (24, 22), (22, 22), (20, 22)):
        heights = [max(line_count(v, size, widths[i] - 32) for i, v in enumerate(r)) * size * LEADING + pad for r in rows]
        head = max(line_count(v, size - 2, widths[i] - 32) for i, v in enumerate(columns)) * (size - 2) * LEADING + 18
        if head + sum(heights) <= HEIGHT:
            break
    else:
        raise DeckError(f"{where}：表格放不下。请减少行数，或把格子里的字写短")
    back = [board(LEFT, TOP - 14, WIDTH, head + sum(heights) + 28, "#ffffff")] if C["look"] == "menu" else []
    return back + [dict(kind="table", x=LEFT, y=TOP, w=WIDTH, h=head + sum(heights), size=size,
                 columns=columns, rows=rows, widths=widths, heights=[head] + heights)]


def bars(s, where):
    rows = []
    for item in items_of(s, "items", 2, 6, where):
        value = item.get("value") if isinstance(item, dict) else None
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value < float("inf"):
            raise DeckError(f"{where}：条形图的 value 要是大于等于 0 的数字")
        rows.append((clean(item.get("label"), where, "label"), value, clean(item.get("display", value), where, "display")))
    top = max(v for _, v, _ in rows)
    if not top:
        raise DeckError(f"{where}：条形图不能全是 0")
    step = min(HEIGHT / len(rows), 124)
    labels = [([(t, False, C["ink"])], 330, step - 12) for t, _, _ in rows]
    shown = [([(d, True, C["ink"])], 190, step - 12) for _, _, d in rows]
    size = fit(labels + shown, (32, 30, 28, 26, 24, 22), where, 1.25)
    out = []
    for i, (_, value, _) in enumerate(rows):
        y = TOP + i * step
        out += [text(LEFT, y + 6, 330, step - 12, labels[i][0], size, anchor="middle", leading=1.25),
                rect(LEFT + 354, y + step / 2 - 20, 600, 40, C["surface"], 6)]
        if value:
            out.append(rect(LEFT + 354, y + step / 2 - 20, max(12, 600 * value / top), 40, C["accent"], 6))
        out.append(text(LEFT + 978, y + 6, 190, step - 12, shown[i][0], size, align="right", anchor="middle", leading=1.25))
    return out


def image(s, where, base):
    return [picture(s, base, where, LEFT, TOP, WIDTH, HEIGHT)]


LAYOUTS = {f.__name__: f for f in (cover, statement, points, steps, layers, team, handoff, timeline, compare, table, bars, image)}
FIELDS = {
    "cover": "subtitle items", "statement": "subtitle", "points": "items image alt", "steps": "items loop",
    "layers": "items loop", "team": "items top bottom then loop", "handoff": "items loop", "timeline": "columns items",
    "compare": "items", "table": "columns rows", "bars": "items", "image": "image alt",
}


def build(deck, base: Path):
    """Validate the deck and return [{title, speaker, length, elements}]."""
    if not isinstance(deck, list) or not deck:
        raise DeckError("页面文件要是一个 JSON 数组，至少一页")
    pages = []
    for number, s in enumerate(deck, 1):
        where = f"第 {number} 页"
        layout = s.get("layout") if isinstance(s, dict) else None
        if layout not in LAYOUTS:
            raise DeckError(f"{where}：layout 可选 {'、'.join(LAYOUTS)}")
        extra = set(s) - {"layout", "title", "note", "speaker", *FIELDS[layout].split()}
        if extra:
            raise DeckError(f"{where}：{layout} 不支持 {'、'.join(sorted(extra))}")
        title = clean(s.get("title"), where, "title")
        elements = []
        plain = layout not in ("cover", "statement")
        if plain:
            paras = [(title, True, C["ink"])]
            size = fit([(paras, 1060, 84)], (42, 38, 34, 32), f"{where}标题", 1.25)
            elements += heading(paras, size)
        body = LAYOUTS[layout](s, where, base) if "image" in FIELDS[layout] or layout == "handoff" else LAYOUTS[layout](s, where)
        words = [p[0] for e in body if e["kind"] == "text" and e["tag"] != "h2" and not e.get("quiet") for p in e["paras"]]
        words += [v for e in body if e["kind"] == "table" for row in [e["columns"], *e["rows"]] for v in row]
        joined = " ".join(words)  # a Latin word reads like about 1.5 Chinese characters
        length = round(len(re.findall(r"[\u4e00-\u9fff]", joined)) + 1.5 * len(re.findall(r"[A-Za-z0-9][\w,.'-]*", joined)))
        if plain:  # short content sits a little lower instead of leaving the bottom half empty
            spare = TOP + HEIGHT - max(e["y"] + e["h"] for e in body)
            for e in body:
                e["y"] += min(max(spare, 0) * 0.35, 90)
        elements += hangers([e for e in body if e.get("hung")]) + body
        quiet = C["on_accent"] if layout == "statement" else C["dim"]
        if s.get("note"):
            paras = [(clean(s["note"], where, "note"), False, quiet)]
            elements.append(text(LEFT, 672, 1040, 28, paras, fit([(paras, 1040, 28)], (19, 18, 17, 16), f"{where}注释")))
        if number > 1:
            elements.append(dict(text(1124, 672, 100, 28, [(str(number), False, quiet)], 19, align="right"), number=True))
        pages.append(dict(title=title, length=length, limit=200 if layout in ("team", "handoff") else CROWDED,  # a diagram is followed, not read through
                           elements=elements,
                          speaker=str(s.get("speaker") or "").strip()))
    return pages


def crowded(pages):
    """Pages that fit but hold more than an audience reads while listening."""
    return [f"第 {i} 页约 {p['length']} 字，超过 {p['limit']} 字，建议精简或拆页，解释放进 speaker。"
            for i, p in enumerate(pages, 1) if p["length"] > p["limit"]]


def load(path: Path, rates=None, code=None):
    text = path.read_text(encoding="utf-8")
    try:
        deck = json.loads(money.convert(text, rates, code) if rates else text)
    except json.JSONDecodeError as exc:
        raise DeckError(f"{path.name} 不是有效的 JSON：第 {exc.lineno} 行，{exc.msg}") from exc
    return build(deck, path.resolve().parent)


# ---------- HTML ----------

def to_html(pages, image_uri) -> str:
    esc = html.escape
    px = lambda n: f"{n:.2f}".rstrip("0").rstrip(".") + "px"
    out = []
    for number, page in enumerate(pages, 1):
        parts = []
        for e in page["elements"]:
            box = f'left:{px(e["x"])};top:{px(e["y"])};width:{px(e["w"])};height:{px(e["h"])}'
            if e["kind"] == "rect":
                edge = f';border:2px solid {e["line"]}' if e["line"] else ""
                parts.append(f'<i style="{box};background:{e["fill"]};border-radius:{px(e["radius"])}{edge}"></i>')
            elif e["kind"] == "image":
                parts.append(f'<img style="{box}" src="{image_uri(e["path"])}" alt="{esc(e["alt"])}">')
            elif e["kind"] == "text":
                place = {"top": "flex-start", "middle": "center", "bottom": "flex-end"}[e["anchor"]]
                body = "".join(
                    f'<{e["tag"]} style="color:{color};font-weight:{700 if bold else 400}">{esc(t)}</{e["tag"]}>'
                    for t, bold, color in e["paras"])
                hide = ' aria-hidden="true"' if e.get("number") or e.get("quiet") else ""
                arrow = " arrow" if e["paras"][0][0] in ARROWS else ""
                parts.append(f'<div class="t{arrow}" style="{box};justify-content:{place};text-align:{e["align"]};'
                             f'font-size:{px(e["size"])};line-height:{e["leading"]}"{hide}>{body}</div>')
            else:
                size = e["size"]
                cols = "".join(f'<col style="width:{px(w)}">' for w in e["widths"])
                head = "".join(f'<th scope="col">{esc(v)}</th>' for v in e["columns"])
                rows = "".join(
                    f'<tr style="height:{px(h)}"><th scope="row" style="color:{C["ink"]}">{esc(r[0])}</th>' +
                    "".join(f"<td>{esc(v)}</td>" for v in r[1:]) + "</tr>"
                    for r, h in zip(e["rows"], e["heights"][1:]))
                parts.append(
                    f'<table style="{box};font-size:{px(size)};color:{C["ink2"]};--line:{C["line"]}"><colgroup>{cols}</colgroup>'
                    f'<thead style="font-size:{px(size - 2)};color:{C["accent"]}">'
                    f'<tr style="height:{px(e["heights"][0])}">{head}</tr></thead><tbody>{rows}</tbody></table>')
        out.append(f'<section class="slide" aria-label="{number} / {len(pages)}" '
                   f'style="background:{C["bg"]}" hidden>{"".join(parts)}</section>')
    return "\n".join(out)


# ---------- PowerPoint ----------

def to_pptx(pages, title: str, out: Path) -> None:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import qn
    from pptx.util import Emu, Pt

    a = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    unit = lambda n: Emu(round(n * 9525))
    points_of = lambda n: Pt(round(n * 0.75, 1))
    rgb = lambda color: RGBColor.from_string(color[1:].upper())
    anchors = dict(top=MSO_ANCHOR.TOP, middle=MSO_ANCHOR.MIDDLE, bottom=MSO_ANCHOR.BOTTOM)
    aligns = dict(left=PP_ALIGN.LEFT, center=PP_ALIGN.CENTER, right=PP_ALIGN.RIGHT)

    def put_text(frame, e):
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.vertical_anchor = anchors[e["anchor"]]
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        for i, (value, bold, color) in enumerate(e["paras"]):
            para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            style_para(para, value, e["size"], bold, color, e["leading"], aligns[e["align"]], e["tag"] == "h2")
            if i:
                para.space_before = points_of(e["size"] * 0.35)

    def style_para(para, value, size, bold, color, leading, align, title=False):
        para.alignment = align
        para.line_spacing = points_of(size * leading)
        run = para.add_run()
        run.text = value
        font = run.font
        font.size, font.bold, font.name = points_of(size), bold, C["fonts"][2 if title else 1 if value in ARROWS and C["look"] != "terminal" else 0]
        font.color.rgb = rgb(color)
        props = run._r.get_or_add_rPr()
        props.set("lang", "zh-CN" if re.search(r"[\u2e80-\u9fff]", value) else "en-US")
        props.find(qn("a:latin")).addnext(parse_xml(f'<a:ea {a} typeface="{C["fonts"][3 if title else 1]}"/>'))

    deck = Presentation()
    # The bundled template is 4:3 with the same height, so widen its layouts for slides added later.
    ratio = unit(W) / deck.slide_width
    deck.slide_width, deck.slide_height = unit(W), unit(H)
    master = deck.slide_master
    for shape in [*master.shapes, *(p for layout in master.slide_layouts for p in layout.placeholders)]:
        if shape._element.spPr.find(qn("a:xfrm")) is not None:
            shape.left, shape.width = Emu(round(shape.left * ratio)), Emu(round(shape.width * ratio))
    deck.core_properties.title = title
    deck.core_properties.author = ""

    for page in pages:
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        title_box = slide.shapes.title
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(C["bg"])
        for e in page["elements"]:
            box = [unit(e[k]) for k in "xywh"]
            if e["kind"] == "rect":
                shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if e["radius"] else MSO_SHAPE.RECTANGLE, *box)
                if e["radius"]:
                    shape.adjustments[0] = min(0.5, e["radius"] / min(e["w"], e["h"]))
                shape.fill.solid()
                shape.fill.fore_color.rgb = rgb(e["fill"])
                if e["line"]:
                    shape.line.color.rgb, shape.line.width = rgb(e["line"]), Pt(1.5)
                else:
                    shape.line.fill.background()
                style = shape._element.find(qn("p:style"))
                if style is not None:  # drops the theme shadow
                    shape._element.remove(style)
            elif e["kind"] == "image":
                shape = slide.shapes.add_picture(str(e["path"]), 0, 0)
                scale = min(box[2] / shape.width, box[3] / shape.height)
                shape.width, shape.height = Emu(int(shape.width * scale)), Emu(int(shape.height * scale))
                shape.left = box[0] + (box[2] - shape.width) // 2
                shape.top = box[1] + (box[3] - shape.height) // 2
                shape._element.nvPicPr.cNvPr.set("descr", e["alt"])
            elif e["kind"] == "text":
                if e["tag"] == "h2":
                    shape = title_box
                    shape.left, shape.top, shape.width, shape.height = box
                    # Keep the title above the backdrop on covers.
                    slide.shapes._spTree.append(shape._element)
                else:
                    shape = slide.shapes.add_textbox(*box)
                put_text(shape.text_frame, e)
                if e.get("number"):  # a live page number survives reordering
                    run = shape.text_frame.paragraphs[0].runs[0]._r
                    field = parse_xml(f'<a:fld {a} id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum"/>')
                    for child in list(run):
                        field.append(child)
                    run.getparent().replace(run, field)
            else:
                grid = slide.shapes.add_table(len(e["rows"]) + 1, len(e["columns"]), *box).table
                grid._tbl.tblPr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
                grid.horz_banding = False
                for i, w in enumerate(e["widths"]):
                    grid.columns[i].width = unit(w)
                for r, (values, h) in enumerate(zip([e["columns"]] + e["rows"], e["heights"])):
                    grid.rows[r].height = unit(h)
                    for i, value in enumerate(values):
                        cell = grid.cell(r, i)
                        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                        cell.margin_left = cell.margin_right = unit(16)
                        cell.margin_top = cell.margin_bottom = unit(6)
                        style_para(cell.text_frame.paragraphs[0], value, e["size"] - (0 if r else 2),
                                   r == 0 or i == 0, C["accent"] if not r else C["ink2"] if i else C["ink"], LEADING, PP_ALIGN.LEFT)
                        props = cell._tc.get_or_add_tcPr()
                        props.insert(0, parse_xml(
                            f'<a:lnB {a} w="9525"><a:solidFill><a:srgbClr val="{C["line"][1:]}"/></a:solidFill></a:lnB>'))
        if page["speaker"]:
            slide.notes_slide.notes_text_frame.text = page["speaker"]
    deck.save(str(out))


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a deck JSON file as editable .pptx files, one per look.")
    parser.add_argument("deck", type=Path)
    parser.add_argument("out", type=Path, help="Existing directory")
    parser.add_argument("--title", default="", help="File title (default: the first slide's title)")
    parser.add_argument("--currency", type=Path, help="Rates JSON: writes one file per look and currency")
    args = parser.parse_args()
    try:
        rates = money.load(args.currency) if args.currency else None
        for look in LOOKS:
            use(look)
            for code in rates["rates"] if rates else [None]:
                pages = load(args.deck, rates, code)
                to_pptx(pages, args.title or pages[0]["title"], args.out / f"{look}{'.' + code if code else ''}.pptx")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Wrote {len(LOOKS)} looks to {args.out} ({len(pages)} slides each)")
    for warning in crowded(pages):
        print(f"[slides] {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
