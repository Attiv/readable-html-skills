# readable-html

把中文或中英混排的研究、教程、技术评审和实施方案做成可离线阅读的单文件 HTML。正文和图表无需联网，读者可以主动打开引用资料。

## 作为技能使用

把仓库内容放在技能目录下的 `readable-html/` 中，确保 `SKILL.md` 位于该目录的第一层。更新前备份本地修改。新开会话即可尝试下面的请求。

> 用 readable-html 把这份方案做成实施手册。用一张图说明先后顺序，给出第一轮试验要填的字段、操作步骤、成功标准和失败后怎么处理。

复杂文档先给出结论和全貌，再用同一个例子解释关键步骤，最后把日志、推导和参数放进可展开的证据区。简单内容直接回答。技能会按读者任务选择图表和版式。手动运行生成器时，图表由正文 HTML 提供。

| 阅读任务 | 推荐呈现 |
| --- | --- |
| 理解系统、排查问题 | 架构图、时序或故障分支，点击节点查看职责和依据 |
| 审查界面 | 高清图、讲解定位和新旧版对照 |
| 制订计划、学习操作 | 里程碑、并行任务、分步图解和可勾选清单 |
| 比较方案和成本 | 同口径表格、趋势图或可调参数的算例 |

## 阅读和分享

- 顶栏搜索可以找到正文、图注和折叠内容，选中结果后会展开对应部分。阅读设置可切换清透、暖纸或文档版式，调整字号和展开细节。
- 点击图片、架构图或「查看大图」可全屏阅读。用按钮或键盘 `+`、`-` 缩放，鼠标拖动或触摸滚动，左右方向键切图，`0` 适应窗口，`Esc` 关闭。
- 目录可继续阅读。更新文档时保留章节和任务 id，清单重新排序也能保留原任务的勾选。默认按文档路径区分，也可用 `--doc-id` 指定稳定标识。记录只在浏览器允许访问同一份本地存储时可用，不随文件同步。
- 打印或导出 PDF 会展示完整的状态表和折叠证据。页面上的筛选条件和展开状态保持不变。

## 演示和导出 PPT

说一句「再加一份 PPT」，技能会从文档提炼精简的页面。打开 HTML 点顶栏「演示」：方向键、空格或点击画面翻页，`F` 全屏，`Esc` 退出。点「导出 PPT」得到可编辑的 `.pptx`，讲解词在演讲者备注里，断网也能导出。格式见 [演示页与 PPT 导出](references/slides.md)。

## 标签页

说「把技术细节放到另一个标签页」，同一份文档就能分给两类读者看。目录跟着标签变，搜索和链接会自动切换，打印时全部输出。

给标签页加 `data-board` 就是看图页：没有目录，内容占满宽度，适合放整张系统图和结论表。组件示例里有现成的交接图（`.handoff`，每个角色一张成果插图）和轨道图（`.track`，AI 与人工在同一条直线上）。

## 中英切换

说「加上英文」，页面顶栏会出现语言按钮。切换后停在同一章节，清单勾选保留，演示和导出的 PPT 也跟着换。

## 手动生成

用 Python 3.9 或更高版本，在仓库根目录运行下例。无需第三方 Python 包。使用 `--slides` 导出 PPT 时另需 `uv` 或 `python-pptx`。

```sh
python3 scripts/assemble.py --title "试饮怎么预约" --body - --out demo.html <<'HTML'
<section class="section">
  <h2 id="booking">确认机型后再约时间</h2>
  <figure class="diagram">
    <ol class="flow" role="list">
      <li><strong>客户</strong>提交机型</li>
      <li><strong>销售</strong>核对兼容性</li>
      <li><strong>双方</strong>确认时间</li>
    </ol>
    <figcaption>示例中，机型不明时先向客户确认。</figcaption>
  </figure>
</section>
HTML
```

可以加 `--style paper`、`tech`、`menu`（菜单屏）、`line`（线路图）或 `claude`（Claude 浅色）改变打开时的主题，读者可在「阅读设置」里切换，演示和导出的 PPT 一起换。添加 `--cover cover.webp --cover-alt "插图说明"` 可内嵌本地 PNG、JPEG 或 WebP，适合主体居中的横图。

正文、导语和元数据 HTML 中的 `img src` 及 SVG `image href` 会自动嵌入。支持本地 PNG、JPEG、WebP、GIF、AVIF、SVG 和已有的图片 data URL。文件输入时相对正文文件的目录解析，标准输入时相对 `--asset-root` 或当前目录解析。默认禁止从素材目录外读取图片，可用 `--asset-root` 指定更上层的公共目录。缺失、远程、越界或使用 `srcset` 的图片会导致生成失败。CSS 背景图需要自行内嵌。

用浏览器打开 `demo.html`。生成器直接内嵌正文 HTML，只使用可信的片段。普通文本应先转义。模板限制网络资源加载，读者仍可主动访问外部链接。

- [编写指南](SKILL.md) 说明怎样选用图表和安排信息。
- [组件示例](references/components.md) 包含系统架构图、流程图、条形图、对比表、代码和可勾选清单。
- 用 `python3 -B scripts/test_assemble.py` 检查生成器，用 `uv run --with python-pptx==1.0.2 python -B scripts/test_slides.py` 检查 PPT 导出。已安装 `playwright-core` 和对应浏览器时，可额外运行 `node scripts/test_reader.cjs chromium` 或 `node scripts/test_reader.cjs webkit`，自定义浏览器路径用 `CHROMIUM_PATH` 或 `WEBKIT_PATH`。生成文档不依赖 Node.js。
