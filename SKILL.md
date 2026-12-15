---
name: readable-html
description: >-
  Generate clean, highly readable, self-contained single-file HTML documents in Chinese or bilingual
  technical prose—especially technical review Q&As, architecture proposals, design comparisons, and
  decision summaries. Use whenever the user asks to create, convert, format, or polish a readable
  HTML report/doc/review/spec, or wants a better reading theme for AI-generated HTML.
---

# Readable HTML Document Skill

将技术评审答复、架构设计方案、调研对比与决策总结，转化为**离线可用、零外链、中英混排舒适、信息层次分明**的单文件 HTML。

默认视觉风格为 **书刊暖纸风（`paper`）**，同时内置 **现代技术文档风（`tech`）**，页面顶部支持实时一键切换风格与浅色/深色模式。

## 1. 先做内容结构化，再生成 HTML（核心原则）

不要把 Markdown 或长段落直接原样塞进标签里。动笔前按以下规则重排内容：

1. **先给总览，再看细节**：
   - 技术评审 / Q&A 类文档：开篇必须放「状态筛选条 + 精简状态总览表」，让读者 5 秒锁定阻塞项与待办。
   - 架构设计 / 方案类文档：开篇放「目标与核心结论」，关键技术选型用「方案对比矩阵」或「决策记录卡（ADR）」表达。
2. **每个 Q&A / 专题严格分四层**：
   - **原问题**（`.question-box`）：清晰复述评审问题，不与次要备注混同。
   - **一句话结论**（`.verdict`）：先给直接答案，不让读者从长段里挖。
   - **结构化说明 / 缺口与方案**：要点列表每条 ≤ 2 句；风险缺口放 `.callout.warn` / `.callout.danger` 并分条；有先后顺序的行动放 `ol.steps`。
   - **渐进披露（`<details class="evidence">`）**：长源码路径、底层实现细则、SQL / 配置片段收进折叠块，正文中只留组件名和结论，降低扫读噪音。
3. **硬性反文字墙红线**：
   - 单个表格单元格尽量 ≤ 60 字（硬上限 ~80 字）；超过时拆列（如拆出「现状 / 缺口」）或下沉到折叠区。
   - 提示框内出现 2 个以上要点必须拆成 `<ul>`。
   - 禁止在标题上方加 ALL-CAPS 英文小标签（eyebrow/kicker）；禁止使用 >1px 彩色左边框（`border-left`）修饰卡片或提示框；禁止用 Emoji 替代 UI 图标；禁止卡片套卡片。

详细组件 HTML 写法按需读取：[references/components.md](references/components.md)
中英混排与文字墙拆解示范按需读取：[references/typography-rules.md](references/typography-rules.md)

## 2. 组装自包含单文件 HTML（优先用脚本，零手抄错误）

1. 将整理好的正文语义 HTML 片段（仅 `<section class="section">...</section>` 序列，不含 `<html>`/`<head>`/`<body>`）写入临时文件（例如 `/tmp/doc-body.html`）。
2. 调用内置组装脚本生成最终单文件 HTML（自动内联 `assets/theme.css`、`assets/reader.js`、`assets/template.html` 并运行可读性自检）：

```bash
python3 ~/.agents/skills/readable-html/scripts/assemble.py \
  --title "文档主标题" \
  --lead "用 1–2 句话交代文档背景、范围与阅读重点。" \
  --meta "分支=develop" \
  --meta "适用范围=AWS 部署评审" \
  --style paper \
  --body /tmp/doc-body.html \
  --footer "文档尾部说明" \
  --out /path/to/output.html
```

- `--style` 可选 `paper`（默认，书刊暖纸风）或 `tech`（现代技术文档风）；读者打开后仍可在右上角实时切换。
- 完成后删除临时正文片段文件。
- **无 shell 环境降级**：直接读取 [assets/template.html](assets/template.html)、[assets/theme.css](assets/theme.css)、[assets/reader.js](assets/reader.js) 并替换占位符拼接。

## 3. 交付前检查

1. 确认脚本 stderr 无 `[readability]` 告警（或已合理处理）。
2. 确认所有进入目录的 `h2` / `h3` 均有唯一 `id`，所有宽表格均带 `responsive-cards` 与 `td[data-label]`。
3. 若环境允许浏览器预览，在桌面端（~1280px）和移动端（~390px）快速验证：无横向溢出、目录与筛选有效、暖纸/文档与浅/深模式切换正常。
