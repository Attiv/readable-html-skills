# 演示页与 PPT 导出

页面内容写在单独的 `deck.json`，用 `--slides deck.json` 传给 `assemble.py`。生成的 HTML 在「设置」里多一个「演示」按钮，演示栏里有「导出 PPT」。PPT 内嵌在页面里，离线可导出，HTML 旁边不另写文件。文字、表格、形状可在 PowerPoint 中编辑，条形图由形状组成，不绑定数据表。

演示的外观跟着文档主题走，内容不变：

| 文档主题（`--style`） | 演示外观 |
| --- | --- |
| `menu` 菜单屏 | 深绿和明黄，卡片像挂在标题下的菜单屏，投屏醒目 |
| `line` 线路图 | 白底蓝线，步骤像地铁站，适合流程和技术内容 |
| `claude` Claude 浅色 | 米白底、珊瑚色、宋体标题，适合长时间看 |
| `clear`、`paper`、`tech` | 深色终端 |

`--style` 只定打开时的主题。读者可以在「设置」里换，也可以在演示栏点「主题」轮换，「导出 PPT」按当前主题导出。四种外观的页面和 PPT 都内嵌在 HTML 里，所以演示图片先压小，一张图会存八份；用了 `--currency` 时，每种货币再各存一套 PPT。

首次导出由 `uv` 下载 `python-pptx`，之后用缓存。

## 从文档提炼成页面

演示是讲给人听的，文档是给人读的。先列出听众离场时要记住的 3 到 5 件事，再分配页面。一般 8 页左右，最多 12 页，细节留在文档里。

- 一页只讲一件事。标题直接写结论，连读所有标题就能听懂全貌。
- 页面上留关键词和数字。解释、背景、过渡语写进 `speaker`，成为 PPT 的演讲者备注。
- 每条 `text` 以一行读完为准，通常不超过 25 字。文档里的长表只选影响决定的行和列。
- 事实、数字、单位和限定条件与文档一致。估算、假设示例和来源写进 `note`，显示在页脚。
- 选能表达关系的版式：先后用 `steps`，系统组成用 `layers`，几个角色怎么接力用 `handoff`（配图）或 `team`（分层框图），阶段和并行用 `timeline`，取舍用 `compare`，数量用 `bars`，查数用 `table`。相邻几页避免全是 `points`。
- 文档讲方案时，第 2 页放一页总览（目标、做法、投入、验收），相近的章节合并成一页。系统图以读者最关心的角色为主体，写清每个角色的功能、责任和交接，文档和演示用同一张；配套平台只占一小块。讲费用时把学习和重做的次数算进去，写明假设。

文字放不下时生成会失败，并指出页码。每种外观都会检查。放得下但超过约 120 字时给 `[slides]` 提醒。两种情况都删减文字或拆成两页，直到没有提醒。

## 版式

`deck.json` 是数组，一项一页。每页必填 `layout` 和 `title`，可选 `note`（页脚一行）和 `speaker`（备注）。文字都是纯文本。

| layout | 用途 | 其他字段 |
| --- | --- | --- |
| `cover` | 封面 | `subtitle`；可加 `items`，2–6 个简短章节名，显示在右栏 |
| `statement` | 整页一句话 | `subtitle` |
| `points` | 1–6 条要点 | `items`：全部是文字，或全部是 `{title, text}`，后者可标 `key`；可加 `image` 和 `alt` |
| `steps` | 2–5 步流程 | `items`：`{title, text}`，可标 `key`；可加 `loop`，画一条从最后一步回到第一步的线，写上带回什么 |
| `layers` | 系统图，2–5 层，从上往下 | `items`：`{title, text}`，`text` 是这一层的 1–5 个部分，可标 `key`，可加 `then` 写明往下传什么；可加 `loop` 写明从最底层回到第一层的内容 |
| `team` | 系统图，讲清几个角色各做什么、对什么负责、怎么交接 | `items`：2–4 个 `{title, text, duty, then}`，`text` 是 1–3 项功能，`duty` 写责任，`then` 是交给下一个角色的东西（3 个字内）；`top`：共用的来源 `{title, text, then}`；`bottom`：1–2 层必经的步骤 `{title, text, then}`，可标 `key`；`then` 写角色交到下层的东西；`loop` 写最后一层带回来源的内容 |
| `handoff` | 有图的接力图：每个角色交出什么，一眼能看出来；给人讲系统时优先用它，框多字多才用 `team` | `items`：2–4 个 `{title, text, by, image, alt}`，`text` 是它做的事，`by` 是留给人工的事；可加 `duty`（责任）、`then`（交给下一个的东西，英文 6 个字母内）、`wide: true`（图加宽）；`loop`：`{from, text, to}`，画在底部的返回箭头 |
| `timeline` | 阶段图，看谁在哪几段做、哪些并行 | `columns`：2–6 个阶段名；`items`：2–7 行 `{title, text, from, to}`，`from`、`to` 是阶段序号，从 1 数起，可标 `key` |
| `compare` | 2–3 栏对照 | `items`：`{title, text}`，`text` 可以是数组，可标 `key` |
| `table` | 2–5 列、1–7 行 | `columns`、`rows` |
| `bars` | 2–6 条横条，从零开始 | `items`：`{label, value, display}`，`display` 是带单位的显示文字 |
| `image` | 整页图 | `image`、`alt` |

图片放在 `deck.json` 同目录或子目录，用 PNG、JPEG 或 GIF。SVG 和 WebP 先转成 PNG。

每页至多给一项加 `"key": true`，它会加底色，用在听众最该记住的那一步或那一栏，标题里提到的重点优先。

## 示例

`handoff` 的图画它交出的成品（脚本、手机里的视频、日历），不画抽象图标；普通图按 232×176、加宽图按 400×176 的比例出 PNG，2 倍大小，带圆角底色。文件名里写 `{look}` 会按配色换图，例如 `scene/script-{look}.png` 对应 `script-menu.png`、`script-line.png`、`script-claude.png`、`script-terminal.png`。每套配色和每种语言都会内嵌一份，图要小。

```json
[
  {"layout": "cover", "title": "先在两家店试新菜单屏", "subtitle": "试点方案，示例数据", "items": ["为什么要改", "怎么试点", "看哪些指标"], "speaker": "先说结论，再讲做法和需要的支持。"},
  {"layout": "statement", "title": "改一次菜单，两家店一起更新", "subtitle": "试点只验证这一件事"},
  {"layout": "points", "title": "现在换菜单要花三种成本", "items": [
    {"title": "跑店", "text": "每次改价都要有人到店换图"},
    {"title": "出错", "text": "各店版本不同，价格对不上"},
    {"title": "等待", "text": "新品上架要等所有店换完"}
  ]},
  {"layout": "steps", "title": "四步完成一次更新", "items": [
    {"title": "改内容", "text": "在后台改价格"},
    {"title": "选门店", "text": "勾选两家试点店"},
    {"title": "发布", "text": "店长确认后发布", "key": true},
    {"title": "核对", "text": "看两家店的屏幕"}
  ]},
  {"layout": "compare", "title": "先试点，比一次铺开更稳", "items": [
    {"title": "先试两家", "text": ["问题少，容易查", "多花两周"]},
    {"title": "直接全铺", "text": ["见效快", "出错会影响所有店"]}
  ]},
  {"layout": "table", "title": "试点只看三个指标", "columns": ["指标", "现在", "目标"], "rows": [
    ["换一次菜单", "2 天", "1 小时"],
    ["价格错误", "每月 4 次", "0 次"],
    ["店员操作", "15 分钟", "不需要"]
  ], "note": "示例数据，试点前先实测现状"},
  {"layout": "bars", "title": "人工占了试点成本的大头", "items": [
    {"label": "人工", "value": 1200, "display": "1,200 元"},
    {"label": "设备", "value": 800, "display": "800 元"},
    {"label": "软件", "value": 200, "display": "200 元"}
  ], "note": "示例数据"},
  {"layout": "layers", "title": "后台发布，门店屏幕自己更新", "items": [
    {"title": "总部", "text": ["菜单图片", "排期"], "then": "发布"},
    {"title": "平台", "text": ["节目管理", "设备管理"], "key": true, "then": "下发节目"},
    {"title": "门店", "text": ["菜单屏", "取餐屏"]}
  ], "loop": "屏幕在线状态"},
  {"layout": "team", "title": "三个人各管一段，店长最后确认", "top": {"title": "菜单资料", "text": ["菜品", "价格", "图片"], "then": "最新价格"}, "items": [
    {"title": "设计", "text": ["排菜单", "做图片"], "duty": "责任：价格不写错", "then": "菜单图"},
    {"title": "运营", "text": ["选门店", "定时间"], "duty": "责任：不漏一家店", "then": "计划"},
    {"title": "技术", "text": ["装屏幕", "查故障"], "duty": "责任：屏幕一直在线"}
  ], "then": "待发布的内容", "bottom": [
    {"title": "店长确认", "text": ["修改", "同意", "退回"], "key": true, "then": "同意过的版本"},
    {"title": "门店屏幕", "text": ["菜单屏", "取餐屏"]}
  ], "loop": "顾客反馈，补回资料"},
  {"layout": "timeline", "title": "培训和试点可以同时进行", "columns": ["准备", "试点", "推广"], "items": [
    {"title": "装屏幕", "text": "两家店", "from": 1, "to": 1},
    {"title": "培训", "text": "店长先学", "from": 1, "to": 2},
    {"title": "更新菜单", "text": "每周一次", "from": 2, "to": 3, "key": true}
  ]},
  {"layout": "points", "title": "开始前要准备好", "items": ["两家店的负责人", "一份最新菜单", "每家店一块可联网的屏幕"]}
]
```

## 核对

打开 HTML 逐页看一遍，再点「导出 PPT」抽查封面、表格和备注。`node scripts/test_slides.cjs report.html` 会检查四种外观的每一页有没有文字溢出。装有 LibreOffice 时可以用 `soffice --headless --convert-to pdf` 渲染 PPT。
