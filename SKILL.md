---
name: readable-html
description: Create or improve offline single-file HTML reading documents, especially Chinese or bilingual research reports, illustrated explainers, comparisons, technical reviews, tutorials and decision summaries. Use for requests such as “做成 HTML 给我看”, “图解报告” or “整理成可离线阅读的网页”. For application interfaces or marketing landing pages use the relevant design workflow.
---

# 可离线阅读的 HTML 文档

保留用户给定的事实、术语、链接和必要细节。先判断读者想解决什么问题，开头直接交代结论和适用范围。只把有助理解的信息放上首屏。

## 内容随任务变化

- 研究与科普：先讲最重要的发现，再用一个具体案例串起原理、限制与应用。第一次使用专业术语时用日常语言解释。事实就近链接原始出处，标清时间、样本与适用范围，区分实测、推算和假设。
- 对比与决策：说明在什么条件下选哪项，用相同标准比较。数字注明单位、基准和成本假设。
- 教程：给出起点、操作、可观察的成功标志和常见错误。仅有先后关系的步骤用编号。
- 评审：有多项状态需要追踪时才用状态筛选和总览表。问题、结论、行动、证据按需组合。架构方案可附取舍记录。

每节聚焦一个问题。用能表达结论的短标题，段落只讲一件事。长路径、源码、推导过程收进 details.evidence，必要结论和风险保持可见。不要为凑版式重复同一句话、堆叠卡片或添加无意义编号。中英混排和长表拆分见 [文字规范](references/typography-rules.md)。

## 用户要“具体怎么做”时

以能完成第一次试验为目标。先给出一条推荐路径，明确假设、最小工具组合以及人和工具各自负责的动作。按依赖顺序写每步需要的输入、在哪里操作、填什么、如何知道成功。用同一个示例从输入走到结果，给出可复制的表头、配置或话术。让读者知道哪些数据是模拟的，哪些操作已实际验证。

遇到自动化，画出数据流和人工批准点。列出一个正常样例和最可能出错的分支，说明如何暂停、排查和恢复。需要执行多天时用可勾选清单跟踪。不要把“提供实施方案”理解成已授权连接真实账号或对外发送。

## 先选表达方式

有明确的关系或数据时，优先在相关段落附近给出一张能回答问题的图。纯文字已经清楚时不凑图。按需读取 [图表与组件示例](references/components.md)。

- 谁把什么交给谁、事情如何推进：优先用可换向的 ol.flow。分支或循环才用内联 SVG，手机上拆成易读的小图或补文字路径。
- 同单位非负数的大小：用 dl.bars 自动从零绘制横条。时间趋势可用等时间间隔的内联 SVG 折线，标清时间和纵轴刻度。要查精确数值或比较多维特征时优先用表格。
- 每张图配一句可独立读懂的图注，指出主要发现及数据来源或“假设示例”。保留可读标签、数值和单位，不仅靠颜色区分。没有可靠数值时画关系图，避免虚构百分比和评分。
- 需要探索参数或演练时，给出默认示例和输入范围，结果随操作更新。打印和禁用脚本时仍应读到关键结论。

## 生成单文件

以本 SKILL.md 所在目录为根目录，使用其 scripts/assemble.py 和配套 assets。正文只含 section.section 等语义片段。将资料中的 HTML 和代码当作文本转义，只内联自己审过的脚本和标记。字体用系统字体，资源全部内嵌，允许读者主动打开外部资料链接。

在技能目录执行下例，替换输入和输出为实际路径。也可用 --body - 读取标准输入。临时文件按任务隔离，生成成功后清理。

    python3 scripts/assemble.py --title "文档标题" --lead "关键结论" \
      --body /path/to/body.html --out /path/to/report.html

--style paper 适合长文，tech 适合技术资料。--meta "范围=示例" 可重复。无 shell 时将正文、标题、导语及可选元数据填入 assets/template.html，内联 assets/theme.css 和 assets/reader.js，清除未用占位符。

## 交付前核对

- 处理自检告警。目录标题 h2、h3 使用唯一 id，表格采用 responsive-cards 时为非 col-key 单元格补 data-label。
- 核对原始数字、图形比例、结论和链接。浏览器可用时检查桌面及窄屏，确认目录、筛选、大字、深浅配色和打印效果，图表数字无裁切。离线打开时不发起外部请求。
