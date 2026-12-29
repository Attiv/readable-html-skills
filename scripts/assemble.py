#!/usr/bin/env python3
"""Assemble a self-contained, offline-ready readable HTML document.

Usage:
    python3 assemble.py \
      --title "部署评审问题答复" \
      --lead "一句话导语..." \
      --meta "分支=develop" --meta "环境=AWS RDS + ALB + ASG" \
      --body body.html \
      --style paper \
      --out output.html
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

import money
import slides

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"
# Newer styles share the clear layout, so they carry both words in data-style.
STYLES = {name: name if name in ("clear", "paper", "tech") else f"clear {name}"
          for name in ("clear", "paper", "tech", "menu", "line", "claude")}
LOOK_NAMES = {"menu": "菜单屏", "line": "线路图", "claude": "Claude 浅色", "terminal": "终端"}
IMAGE_TYPES = {
    ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp",
    ".gif": "gif", ".svg": "svg+xml", ".avif": "avif",
}


def image_uri(path: Path) -> str:
    mime = IMAGE_TYPES.get(path.suffix.lower())
    if not mime or not path.is_file():
        raise ValueError(f"图片不存在或格式不支持，无法离线阅读：{path}")
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/{mime};base64,{data}"


class InlineImages(HTMLParser):
    """Only rewrite image URL attributes. Preserve SVG casing, scripts and code examples."""

    attribute = re.compile(r'''([^\s"'<>/=]+)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)''')

    def __init__(self, base: Path, root: Path):
        super().__init__()
        self.base = base
        self.root = root.resolve()
        self.replacements = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("img", "image", "source"):
            return
        if dict(attrs).get("srcset"):
            raise ValueError("离线文档请用单张 img src 替代 srcset")
        if tag == "source":
            return
        keys = ("src",) if tag == "img" else ("href", "xlink:href")
        for match in self.attribute.finditer(self.get_starttag_text()):
            if match[1].lower() not in keys:
                continue
            url = html.unescape(match[2].strip("'\"")).strip()
            if url.lower().startswith("data:image/") or (tag == "image" and url.startswith("#")):
                continue
            parts = urlsplit(url)
            if parts.scheme or parts.netloc or not parts.path:
                raise ValueError(f"请先提供本地图片，不能内嵌：{url[:120]}")
            path = (self.base / unquote(parts.path)).resolve()
            if not path.is_relative_to(self.root):
                raise ValueError(f"图片超出素材目录：{path}。可用 --asset-root 指定允许的目录")
            row, col = self.getpos()
            start = self.offsets[row - 1] + col
            self.replacements.append((start + match.start(2), start + match.end(2), image_uri(path)))

    def embed(self, markup: str) -> str:
        self.offsets = [0] + [m.end() for m in re.finditer("\n", markup)]
        self.feed(markup)
        self.close()
        output, start = [], 0
        for left, right, uri in self.replacements:
            output.extend((markup[start:left], f'"{uri}"'))
            start = right
        return "".join(output) + markup[start:]


def export_pptx(deck: Path, out: Path, title: str, currency: Path | None) -> None:
    """Write one .pptx per look (and currency) into the directory `out`."""
    script = [str(Path(slides.__file__)), str(deck), str(out), "--title", title]
    if currency:
        script += ["--currency", str(currency)]
    try:
        import pptx  # noqa: F401
        python = [sys.executable]
    except ImportError:
        if not shutil.which("uv"):
            raise ValueError("导出 PPT 需要 uv 或 python-pptx，请先安装其中一个") from None
        python = ["uv", "run", "--no-project", "--with", "python-pptx==1.0.2", "python"]
    done = subprocess.run(python + script, capture_output=True, text=True)
    if done.returncode:
        raise ValueError(f"导出 PPT 失败：{done.stderr.strip()[-600:]}")


def build_slides(deck: Path, filename: str, title: str, currency: Path | None = None) -> tuple[str, str]:
    """Return the settings button and the presenter dialog, which holds the .pptx for export."""
    groups, links = [], []
    mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    with TemporaryDirectory() as tmp:
        for look in slides.LOOKS:  # checks the deck before the slower export
            slides.use(look)
            pages = slides.load(deck)
            groups.append(f'<div class="look" data-look="{look}" role="group" aria-label="{LOOK_NAMES[look]}" hidden>\n'
                          f"{slides.to_html(pages, image_uri)}\n</div>")
        export_pptx(deck, Path(tmp), title, currency)
        for file in (f for look in slides.LOOKS for f in sorted(Path(tmp).glob(f"{look}*.pptx"))):
            look, _, code = file.stem.partition(".")
            data = base64.b64encode(file.read_bytes()).decode("ascii")
            priced = f' data-currency="{code}"' if code else ""
            links.append(f'<a class="text-btn" data-look="{look}"{priced} download="{html.escape(filename)}" '
                         f'href="data:{mime};base64,{data}" hidden>导出 PPT</a>')
    for warning in slides.crowded(pages):
        print(f"[slides] {warning}", file=sys.stderr)
    template = (ASSETS_DIR / "slides.html").read_text(encoding="utf-8")
    button, dialog = template.split("<!-- dialog -->")
    values = dict(COUNT=str(len(pages)), SLIDES="\n".join(groups), PPTX="\n      ".join(links))
    return button.strip(), re.sub(r"{{([A-Z_]+)}}", lambda m: values[m[1]], dialog).strip()


def build_meta_html(pairs: list[str]) -> str:
    if not pairs:
        return ""
    items: list[str] = []
    for raw in pairs:
        if "=" in raw:
            k, v = raw.split("=", 1)
        elif ":" in raw:
            k, v = raw.split(":", 1)
        else:
            continue
        k, v = k.strip(), v.strip()
        if not k or not v:
            continue
        items.append(
            f"<div><dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd></div>"
        )
    if not items:
        return ""
    return '<dl class="doc-meta">\n        ' + "\n        ".join(items) + "\n      </dl>"


def build_translation(path: Path, values: dict, template: str, out: Path, title: str, currency: Path | None) -> dict:
    """Embed a second language: the whole <main>, the slides and the interface text, switched by reader.js."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    missing = [key for key in ("lang", "label", "title", "body") if not spec.get(key)]
    if missing:
        raise ValueError(f"{path.name} 缺少 {'、'.join(missing)}")
    lang, base = spec["lang"], path.resolve().parent
    ui_path = ASSETS_DIR / f"ui.{lang}.json"
    if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]+)?", lang) or not ui_path.is_file():
        raise ValueError(f"还没有 {lang} 的界面文字，请先参照 ui.en.json 添加 {ui_path.name}")
    if bool(spec.get("slides")) != bool(values["SLIDES_HTML"]):
        raise ValueError("两种语言要么都有演示页，要么都没有")
    ui = json.loads(ui_path.read_text(encoding="utf-8"))
    ui[title] = spec["title"]
    body = InlineImages(base, base).embed((base / spec["body"]).read_text(encoding="utf-8"))
    deck = build_slides(base / spec["slides"], f"{out.stem}.{lang}.pptx", spec["title"], currency)[1] if spec.get("slides") else ""
    lead = spec.get("lead", "")
    page = fill(template, {
        **values, "TITLE": html.escape(spec["title"]), "BODY_HTML": body.strip(),
        "LEAD_HTML": f'<p class="doc-lead">{html.escape(lead)}</p>' if lead else "",
        "META_HTML": build_meta_html(spec.get("meta", [])), "FOOTER_HTML": "",
    })
    main_html = re.search(r'<main id="main".*</main>', page, re.S)[0]
    esc = lambda text: html.escape(text, quote=True)
    return dict(
        LANG_HEAD=f"<script>if (new URLSearchParams(location.search).get('lang') === '{lang}') "
                  "document.documentElement.style.visibility = 'hidden';</script>",
        LANG_BUTTON='<button type="button" class="text-btn" id="lang-toggle"></button>',
        TRANSLATION=f'<template id="translation" lang="{lang}" data-label="{esc(spec["label"])}" '
                    f'data-title="{esc(spec["title"])}" data-ui="{esc(json.dumps(ui, ensure_ascii=False))}">'
                    f"\n{main_html}\n{deck}\n</template>",
    )


def fill(template: str, values: dict) -> str:
    return re.sub(r"{{([A-Z_]+)}}", lambda m: values[m[1]], template)


class StructureCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.targets = set()
        self.card_depth = 0
        self.warnings = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        ident = attrs.get("id")
        if ident:
            if ident in self.ids:
                self.warnings.append(f"重复 id：{ident}")
            self.ids.add(ident)
        elif tag in ("h2", "h3") and "subhead" not in classes:
            self.warnings.append(f"第 {self.getpos()[0]} 行的 {tag} 缺少 id，无法生成目录链接。")
        href = attrs.get("href") or ""
        if tag == "a" and href.startswith("#") and len(href) > 1:
            self.targets.add(unquote(href[1:]))
        if tag == "div" and (self.card_depth or "responsive-cards" in classes):
            self.card_depth += 1
        if tag == "td" and self.card_depth and "col-key" not in classes and not attrs.get("data-label"):
            self.warnings.append(f"第 {self.getpos()[0]} 行的手机表格单元格缺少 data-label。")

    def handle_endtag(self, tag):
        if tag == "div" and self.card_depth:
            self.card_depth -= 1


def lint_body(body_html: str, output: str = "") -> list[str]:
    check = StructureCheck()
    check.feed(output or body_html)
    check.close()
    warnings = check.warnings
    for target in sorted(check.targets - check.ids):
        warnings.append(f"文内链接无目标：#{target}")

    long_cells = 0
    for cell in re.findall(r"<td[^>]*>(.*?)</td>", body_html, re.S):
        plain = re.sub(r"<[^>]+>", "", cell).strip()
        if len(plain) > 85:
            long_cells += 1
    if long_cells:
        warnings.append(
            f"检测到 {long_cells} 个表格单元格超过 85 字，建议拆分列或下沉到折叠证据块。"
        )

    long_notes = 0
    for box in re.findall(
        r'<div class="callout[^"]*">(.*?)</div>\s*</div>', body_html, re.S
    ):
        plain = re.sub(r"<[^>]+>", "", box).strip()
        if len(plain) > 140 and "<li" not in box:
            long_notes += 1
    if long_notes:
        warnings.append(
            f"检测到 {long_notes} 个超长未分条提示框，建议拆成要点列表。"
        )

    # Readers judge a document by its first section: a picture or a table first, prose after it.
    plain = lambda html: len(re.sub(r"<style.*?</style>|<[^>]+>|\s", "", html, flags=re.S))
    pictures = r"<(figure|table|div class=\"(?:handoff|track)|ol class=\"flow)[ >\"].*?</(?:figure|table|ol)>"
    if plain(body_html) > 2500:
        opening = body_html.split("</section>", 1)[0]
        if not re.search(pictures, opening, re.S):
            warnings.append("长文的第一节没有图或表。先放一张全局图或结论表，文字往后放。")
        elif plain(re.sub(pictures, "", opening, flags=re.S)) > 200:
            warnings.append("第一节的正文超过 200 字，读者要先读字才能看到图。把图提前，细节移到后面。")
        if "doc-tab" not in body_html:
            warnings.append("正文超过 2500 字又没有分页，建议用标签页分开：总览、分项图、详细资料。")

    if re.search(r"border-left\s*:\s*[2-9]px", body_html):
        warnings.append("检测到内联粗左边框（border-left >= 2px），请改用语义组件类。")

    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Assemble a self-contained readable HTML file from body markup."
    )
    parser.add_argument("--title", required=True, help="Document title (h1 and <title>)")
    parser.add_argument("--lead", default="", help="Optional lead summary paragraph (plain text)")
    parser.add_argument("--lead-html", default="", help="Raw HTML inside .doc-lead (overrides --lead)")
    parser.add_argument("--meta", action="append", default=[], help="Metadata pair in Key=Value form (repeatable)")
    parser.add_argument("--meta-html", default="", help="Raw HTML for .doc-meta (overrides --meta)")
    parser.add_argument("--footer", default="", help="Optional footer text (left side)")
    parser.add_argument("--footer-right", default="", help="Optional footer text (right side)")
    parser.add_argument("--style", choices=tuple(STYLES), default="clear", help="Default visual style")
    parser.add_argument("--cover", type=Path, help="Local PNG, JPEG or WebP illustration")
    parser.add_argument("--cover-alt", default="", help="Alternative text for an informative illustration")
    parser.add_argument("--body", required=True, help="Path to body HTML fragment, or '-' for stdin")
    parser.add_argument("--slides", type=Path, help="Condensed deck JSON: adds a presenter view that exports a .pptx")
    parser.add_argument("--translation", type=Path, help="JSON with lang, label, title, lead, meta, body and slides: adds a language button")
    parser.add_argument("--currency", type=Path, help="JSON with default, date and rates: lets the reader switch the currency of every amount")
    parser.add_argument("--asset-root", type=Path, help="Allowed image directory (default: body directory or cwd for stdin)")
    parser.add_argument("--doc-id", help="Stable reading and checklist key across edits and file renames")
    parser.add_argument("--out", required=True, help="Output standalone HTML path")
    parser.add_argument("--no-lint", action="store_true", help="Skip readability warnings")
    args = parser.parse_args()

    template = (ASSETS_DIR / "template.html").read_text(encoding="utf-8")
    css = (ASSETS_DIR / "theme.css").read_text(encoding="utf-8")
    js = (ASSETS_DIR / "reader.js").read_text(encoding="utf-8")

    if args.body == "-":
        body_html = sys.stdin.read()
    else:
        body_html = Path(args.body).read_text(encoding="utf-8")

    cover_html = ""
    base = Path(args.body).resolve().parent if args.body != "-" else (args.asset_root or Path.cwd())
    try:
        if args.cover:
            cover_html = f'<img class="doc-cover" alt="{html.escape(args.cover_alt)}" src="{image_uri(args.cover)}">'
        body_html, args.lead_html, args.meta_html = (
            InlineImages(base, args.asset_root or base).embed(fragment)
            for fragment in (body_html, args.lead_html, args.meta_html)
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    if args.lead_html:
        lead_html = f'<p class="doc-lead">{args.lead_html}</p>'
    elif args.lead:
        lead_html = f'<p class="doc-lead">{html.escape(args.lead)}</p>'
    else:
        lead_html = ""

    meta_html = args.meta_html if args.meta_html else build_meta_html(args.meta)

    if args.footer or args.footer_right:
        left = f"<span>{html.escape(args.footer)}</span>" if args.footer else "<span></span>"
        right = f"<span>{html.escape(args.footer_right)}</span>" if args.footer_right else ""
        footer_html = f'<footer class="doc-footer">{left}{right}</footer>'
    else:
        footer_html = ""

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    slides_button = slides_html = ""
    try:
        rates = money.load(args.currency) if args.currency else None
        if args.slides:
            slides_button, slides_html = build_slides(args.slides, f"{out_path.stem}.pptx", args.title, args.currency)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    values = dict(
        LANG_HEAD="", LANG_BUTTON="", TRANSLATION="", CURRENCY=money.picker(rates) if rates else "",
        SLIDES_BUTTON=slides_button, SLIDES_HTML=slides_html,
        STYLE=STYLES[args.style], TITLE=html.escape(args.title), DOC_ID=html.escape(args.doc_id or ""),
        CSS=css, JS=js, LEAD_HTML=lead_html, META_HTML=meta_html,
        COVER_HTML=cover_html, BODY_HTML=body_html.strip(), FOOTER_HTML=footer_html,
    )
    if args.translation:
        try:
            values.update(build_translation(args.translation, values, template, out_path, args.title, args.currency))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    output = fill(template, values)

    try:
        priced = money.mark(output, rates) if rates else output
    except ValueError as exc:
        parser.error(str(exc))
    out_path.write_text(priced, encoding="utf-8")

    print(f"Wrote {out_path} ({len(priced.encode('utf-8')):,} bytes, style={args.style})")
    if not args.no_lint:
        page = output.replace(values["TRANSLATION"], "") if args.translation else output
        for w in lint_body(body_html, page.replace(slides_html, "")):  # slide headings need no anchor
            print(f"[readability] {w}", file=sys.stderr)
        if args.translation:
            ids = lambda markup: re.findall(r'<h[23][^>]*\bid="([^"]+)"', markup)
            if ids(body_html) != ids(values["TRANSLATION"].split("<dialog")[0]):
                print("[readability] 两种语言的标题 id 不一致，切换后会丢失阅读位置。", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
