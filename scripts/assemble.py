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
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"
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
    parser.add_argument("--style", choices=("clear", "paper", "tech"), default="clear", help="Default visual style")
    parser.add_argument("--cover", type=Path, help="Local PNG, JPEG or WebP illustration")
    parser.add_argument("--cover-alt", default="", help="Alternative text for an informative illustration")
    parser.add_argument("--body", required=True, help="Path to body HTML fragment, or '-' for stdin")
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

    values = dict(
        STYLE=args.style, TITLE=html.escape(args.title), DOC_ID=html.escape(args.doc_id or ""),
        CSS=css, JS=js, LEAD_HTML=lead_html, META_HTML=meta_html,
        COVER_HTML=cover_html, BODY_HTML=body_html.strip(), FOOTER_HTML=footer_html,
    )
    output = re.sub(r"{{([A-Z_]+)}}", lambda m: values[m[1]], template)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(output, encoding="utf-8")

    print(f"Wrote {out_path} ({len(output.encode('utf-8')):,} bytes, style={args.style})")
    if not args.no_lint:
        for w in lint_body(body_html, output):
            print(f"[readability] {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
