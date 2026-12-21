# readable-html

把中文或中英混排的研究、教程、技术评审和实施方案做成可离线阅读的单文件 HTML。正文和图表无需联网，读者可以主动打开引用资料。

## 作为技能使用

把仓库内容放在技能目录下的 `readable-html/` 中，确保 `SKILL.md` 位于该目录的第一层。更新前备份本地修改。新开会话即可尝试下面的请求。

> 用 readable-html 把这份方案做成实施手册。用一张图说明先后顺序，给出第一轮试验要填的字段、操作步骤、成功标准和失败后怎么处理。

使用技能编写文档时会主动按内容配图。多组件系统默认画架构图，关键操作可补充数据流或时序图，路线图可标出并行任务和依赖。手动运行生成器时，图表由正文 HTML 提供。

默认使用清透版式。打开「阅读设置」可以选择清透、暖纸或文档版式，切换大字、展开细节。深浅模式单独切换。长目录默认只显示主章节，可点「显示小节」。目录支持继续阅读。上次章节与清单勾选依赖浏览器本地存储，移动文件或更新正文后会重新记录。

## 手动生成

用 Python 3.9 或更高版本，在仓库根目录运行下例。无需第三方 Python 包。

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

可以加 `--style paper` 或 `--style tech` 改变默认版式。添加 `--cover cover.webp --cover-alt "插图说明"` 可内嵌本地 PNG、JPEG 或 WebP，适合主体居中的横图。

用浏览器打开 `demo.html`。生成器直接内嵌正文 HTML，只使用可信的片段。普通文本应先转义。

- [编写指南](SKILL.md) 说明怎样选用图表和安排信息。
- [组件示例](references/components.md) 包含系统架构图、流程图、条形图、对比表、代码和可勾选清单。
- 用 `python3 -B scripts/test_assemble.py` 检查目录与表格校验。改动阅读器后，还需在窄屏和桌面上检查交互和打印。
