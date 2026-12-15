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
import html
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"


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


def lint_body(body_html: str) -> list[str]:
    """Run lightweight readability & craft-floor checks on body markup."""
    warnings: list[str] = []

    h_without_id = [
        m for m in re.finditer(r"<h([23])([^>]*)>(.*?)</h\1>", body_html, re.S)
        if not re.search(r"\bid=", m.group(2)) and "subhead" not in m.group(2)
    ]
    if h_without_id:
        warnings.append(
            f"{len(h_without_id)} 个 h2/h3 缺少 id 属性，将不会出现在左侧自动目录中。"
        )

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
    parser.add_argument("--lead", default="", help="Optional lead summary paragraph (plain text or inline HTML)")
    parser.add_argument("--lead-html", default="", help="Raw HTML inside .doc-lead (overrides --lead)")
    parser.add_argument("--meta", action="append", default=[], help="Metadata pair in Key=Value form (repeatable)")
    parser.add_argument("--meta-html", default="", help="Raw HTML for .doc-meta (overrides --meta)")
    parser.add_argument("--footer", default="", help="Optional footer text (left side)")
    parser.add_argument("--footer-right", default="", help="Optional footer text (right side)")
    parser.add_argument("--style", choices=("paper", "tech"), default="paper", help="Default visual style")
    parser.add_argument("--body", required=True, help="Path to body HTML fragment, or '-' for stdin")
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

    output = (
        template.replace("{{STYLE}}", args.style)
        .replace("{{TITLE}}", html.escape(args.title))
        .replace("{{CSS}}", css)
        .replace("{{JS}}", js)
        .replace("{{LEAD_HTML}}", lead_html)
        .replace("{{META_HTML}}", meta_html)
        .replace("{{BODY_HTML}}", body_html.strip())
        .replace("{{FOOTER_HTML}}", footer_html)
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(output, encoding="utf-8")

    print(f"Wrote {out_path} ({len(output.encode('utf-8')):,} bytes, style={args.style})")
    if not args.no_lint:
        for w in lint_body(body_html):
            print(f"[readability] {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
