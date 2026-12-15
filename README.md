# readable-html

把技术评审、架构方案、调研对比和决策摘要整理成离线可用的单文件 HTML。支持中英混排、目录、浅色／深色切换，以及书刊风和技术文档风。

## 作为技能使用

将仓库文件夹放到工具的技能目录，保留里面的 SKILL.md、assets、references 和 scripts。例如 Codex 可用 ~/.agents/skills/readable-html。告诉助手「用 readable-html 把这份方案做成一页 HTML」。

## 手动生成

把正文写成语义化 HTML 片段（例如包含标题、段落的 section），从仓库根目录运行：

    python3 scripts/assemble.py --title "技术评审" --style paper --body body.html --out report.html

将 paper 改为 tech 可选择技术文档风，也可以在生成后的网页里切换。用浏览器打开 report.html 即可，无需服务。完整说明见 [SKILL.md](SKILL.md)。
