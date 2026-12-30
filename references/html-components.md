# HTML 片段组件手册

教程里的每个片段（`pages/*.html`、`nodes/*.html`）都是**放入页面内的纯内容 HTML 片段**（知识点节点另有约束：只写「知识点 / 真题及讲解 / 自测题」三块，见 §15），不要写 `<!DOCTYPE>`、`<html>`、`<head>`、`<body>`、`<script>`、`<style>`，也**不要写 `<h1>`**（页面标题、五星重要度与节点头部由构建脚本根据 `outline.json` 自动生成）。

## 片段基本规则

- **标题与链接分页面类型**：文档页小节标题从 `<h2>` 开始（指南/考频页例外，结构见 §8、§12–§14）；**知识点节点内禁用 `<h1>/<h2>/<h3>`、`<a>`、`<button>`**，小标题用 `<p><strong>…</strong></p>` 或四段式固定标签。
- 文档页确需跨页跳转时 `<a>` 写 `href="#ch02"` 或知识点 `href="#kp-..."`（页面 id 或保留节点 id），不要用页内任意锚点（路由占用了 `hash`）。节点内的先修链接由构建器按 `prereq` 自动生成，不要手写。
- 公式：统一用 **LaTeX**（模板通过 `<script src>` 从 jsDelivr 官方 CDN 加载固定版本 MathJax `3.2.2` `tex-svg` 渲染器，带 SRI 完整性哈希、不内联打包压缩代码；公式首次渲染需联网，离线时正文与自测正常、公式显示 LaTeX 源码）。行内公式写 `$...$`（如 `$T(n) = O(n \log n)$`、`$a_{i}$`、`$2^{n}$`），独立主公式写 `<div class="formula">$$...$$<span class="formula-note">注释</span></div>`（注释放在 `$$` 之外）。用 `\frac{}{}`、`\sum_{...}^{...}`、`\prod`、`\sqrt{}`、`\binom{}{}` 等规范写法，不要手写 `<sub>`/`<sup>` 拼复杂公式。**务必用原始字符串或双反斜杠写 LaTeX**：普通字符串里 `\frac` / `\times` 会被转义成控制字符，构建器会直接报 `BuildError` 拦截。
- **知识点四段式与全部写作硬规则**：统一以 `references/writing-guide.md`（规则母本）为准，本手册只提供组件代码结构，不再另抄一份规则正文。节点只有「知识点（四段式 + 可选演算块）→ 真题及讲解 → 自测题」三块；有新名词才写 `.terms`（零新名词省略），名词块按 `term-hd → quote → sym → plain` 排列，前置衔接融入「概念联系」，可选 SVG/步骤表放在必记清单之后、首个 `.past-q` 之前（见 §18）；讲解六要素与 10 条自检见 `writing-guide.md` §2.4，步骤/对比表须给出「做什么 / 为什么 / 怎么验」的信息，`mem-tag` 可用「易错」「边界」。
- 颜色：内联 SVG 里用 `var(--brand)`、`var(--brand-soft)`、`var(--ink)`、`var(--muted)`、`var(--line)`、`var(--hot)`、`var(--warm)`、`var(--good)` 或 `currentColor`，**不要写死黑/白**（深色模式下会看不清）。
- 不引用任何外部图片或 CDN 链接；需要图就用内联 SVG 或表格。
- 少用行内 `style`，统一用下列组件类。
- 配色与字号不要写死在片段行内 `style` 里：全局颜色与字号统一走 `outline.json.theme`（见 `SKILL.md`「配色与字体大小」节，未配置时用内置默认这套）。

## 1. 导语（手写片段不用 `.lead`）

作者手写的任何节点或文档页片段都不写 `.lead` 导语、章节概述或「本章考什么」。侧栏「放弃清单」页的开头一句由 `build_tutorial.py` 内部自动生成，不需要也不允许在片段里手写。

## 2. 双栏对比（`.grid2`，不要在里面套 `.card`）

节点或文档页需要两栏并排对比时，直接写无 class 的栏位容器（在节点内只用在本就允许的知识点正文里）：

```html
<div class="grid2">
  <div><p><strong>顺序表</strong></p><ul><li>连续内存，随机访问快</li><li>中间插入要挪元素</li></ul></div>
  <div><p><strong>链表</strong></p><ul><li>分散结点，指针串接</li><li>已知前驱插入快</li></ul></div>
</div>
```

## 3. 必记清单（`.memlist` + `.mem-tag`）

「必记」段固定写法（每条 `<li>` 只放一个公式 / 定理 / 要点 / 思路，标签按学科选「公式/定理/思路」或「要点/口诀/模板/思路」）：

```html
<p><strong>必记</strong>：</p>
<ol class="memlist">
  <li><span class="mem-tag">公式</span>在第 <span class="fml">$i$</span> 个位置插入需后移 <span class="fml">$n-i+1$</span> 个元素，平均 <span class="fml">$n/2$</span> 个。</li>
  <li><span class="mem-tag">思路</span>先写后移个数公式，再代边界 $i=1$ 或 $i=n+1$ 检查。</li>
</ol>
```

## 4. 公式块（知识点正文里加 `fml` 突出）

```html
<div class="formula fml">
  $$T(n) = 2T\left(\frac{n}{2}\right) + O(n) \;\Rightarrow\; T(n) = O(n \log n)$$
  <span class="formula-note">主定理情形 2：$a = 2,\ b = 2,\ f(n) = O(n)$</span>
</div>
```

知识点正文四段式（名词逐块「教材原话 → 符号 → 通俗」，长定义分行 → 概念联系 → 必记 → 定理旁证明按钮）的完整写法：

```html
<div class="terms">
  <div class="term">
    <div class="term-hd"><span class="def">群作用</span></div>
    <div class="quote">
      <div class="qline">设 G 是有限群，单位元为 e，X 是一个有限集合。若对任意的 $g\in G$ 和任意的 $x\in X$，在 X 中有一个元素与它们对应，记为 $g\cdot x$（在不致混淆时记为 gx），且这一对应关系满足</div>
      <div class="clause">(a) 对任意的 $x\in X$，$ex=x$；</div>
      <div class="clause">(b) 对任意的 $g,h\in G$ 和任意的 $x\in X$，$h(gx)=(hg)x$，</div>
      <div class="qline">则称 G 作用在集合 X 上。</div>
    </div>
    <div class="sym">符号：<span class="fml">$g\cdot x$</span>，<span class="fml">$G\times X\rightarrow X$</span></div>
    <div class="plain">通俗：用群元素搬动集合里的物体。</div>
  </div>
  <div class="term">
    <div class="term-hd"><span class="def">随机访问</span></div>
    <div class="quote usage">……（教材未单列定义时按上下文如实说明，不伪造原话）</div>
    <div class="sym">符号：<span class="fml">$O(1)$</span></div>
    <div class="plain">通俗：按下标直接取元素。</div>
  </div>
</div>
<p><strong>概念联系</strong>：元素连续排开，首地址加下标偏移就能直接取到第 i 个元素，所以顺序表支持随机访问；代价是插删要挪元素。</p>
<p><strong>必记</strong>：</p>
<ol class="memlist">
  <li><span class="mem-tag">公式</span>随机访问 <span class="fml">$O(1)$</span>。</li>
  <li><span class="mem-tag">公式</span>插入、删除平均移动 <span class="fml">$O(n)$</span> 个元素。</li>
  <li><span class="mem-tag">思路</span>频繁按下标查选顺序表，频繁中间插删选链表。</li>
</ol>
```

## 4.1 定理旁证明按钮（`.theorem` + `details.proof`）

定理正文与「证明」按钮写在同一行 `<div class="theorem">` 里，收起时按钮以胶囊形式紧跟定理句尾，点击后证明正文在下方展开；**不要把证明直接摊在正文里**。在知识点四段式中，它通常放在「必记」的 `<li><span class="mem-tag">定理</span>…` 条目内。

```html
<div class="theorem"><span class="def">拉格朗日定理</span>：若 <span class="fml">$H\leq G$</span>，则 <span class="fml">$|G|=[G:H]\cdot|H|$</span>，从而 <span class="fml">$|H|\mid|G|$</span>。<details class="proof"><summary>证明</summary><div class="proof-body"><p>把 $G$ 按左陪集 $aH$ 分块：任意两个左陪集要么相等要么不相交，且映射 $h\mapsto ah$ 是双射，故每块大小都是 $|H|$。设共有 $[G:H]$ 块，相加即得 $|G|=[G:H]\cdot|H|$。</p></div></details></div>
```

## 5. 步骤列表

```html
<ol class="steps">
  <li><strong>找基准</strong>：把当前区间的第一个元素作为 pivot。</li>
  <li><strong>分区</strong>：小于 pivot 的放左边，大于的放右边。</li>
  <li><strong>递归</strong>：对左右两个子区间重复上述过程。</li>
</ol>
```

## 6. 自测题（先作答，再看答案解析）

选项题（单选 / 多选 / 判断）把选项写成独立列表；模板负责让选项可点并自动判对错：

```html
<div class="quiz-item">
  <div class="quiz-q"><span class="qn">Q1</span><span class="badge soft">单选</span> 顺序表插入元素的平均时间复杂度是？</div>
  <ol class="q-opts" data-answer="C">
    <li>O(1)</li>
    <li>O(log n)</li>
    <li>O(n)</li>
    <li>O(n<sup>2</sup>)</li>
  </ol>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer">
    <p><span class="ans-key">答案：C</span></p>
    <p>解析：平均要移动 n/2 个元素，所以是 O(n)。</p>
  </div></details>
</div>
```

非选择题（填空 / 简答 / 计算 / 编程 / 算法设计）不写选项，模板只放一个「答案解析」按钮：

```html
<div class="quiz-item">
  <div class="quiz-q"><span class="qn">Q2</span><span class="badge soft">计算</span> 求 T(n) = T(n-1) + n 的时间复杂度。</div>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：O(n²)</span></p><p>解析：展开为 n+(n−1)+…+1 = n(n+1)/2。</p></div></details>
</div>
```

- **`.ans-key` 只包最终答案**：`<span class="ans-key">` 用绿色加粗字，只放简短最终结论（如 `答案：B`、`答案：$6$`；证明题可写 `结论：等式成立`）；解析步骤另起 `<p>解析：…</p>`，采分点/模板另起 `<p><strong>采分点</strong>：…</p>`，不要把整段解析塞进 `.ans-key`（真题 `.past-q` 的答案解析块也严格按本节同一格式书写）。

- **作答后才显示答案**：模板初始化时把 `<details class="quiz-a">` 归一化为 `.quiz-a` 并在提交前隐藏；同时自动插入作答控件：
  - **有 `.q-opts`** → 选项可点选（`role=radio / checkbox`，键盘 Enter / 空格也可选）；点「提交答案」后自动判对错（正确项标绿 ✓、选错的标红 ✗，显示「✓ 选对了 / ✗ 选错了 · 正确答案 X（选项）」）再揭示「答案与解析」；自测题答对**自动记为做对**并计入掌握度。
  - **没有 `.q-opts`**（所有非选择题：填空 / 简答 / 计算 / 算法设计 / 排序 / 变式…）→ **不生成答题框，只放一个「答案解析」按钮**，点一下直接揭示解析；自测题之后才出现「做对了 / 做错了，记到疑问本」由自己判分（做对计入掌握度；做错写入疑问本并取消该题做对标记），不自动记做对。选择题（`.q-opts`）**答错时自测底栏只留一个「记到疑问本」按钮**（不再给「做对了」）；答对自动记为做对并计入掌握度，底栏保留「做对了 ✓ / 做错了，记到疑问本」可改。
- **选项写法**：`<ol class="q-opts" data-answer="C">`，每个选项一个 `<li>`，**不要手写 A. B. C.**（模板用 CSS 计数器自动加字母，并按选项长度自动排成一行 4 / 2 / 1 个：很短 4 列、中等 2 列、较长或含 `<br>`/公式块 1 列，窄屏自动降级）；`data-answer` 必填，写正确选项字母；多选写 `data-multi="1"` 且 `data-answer="AC"`（模板另有前端兜底：只要答案字母数 >1 就自动按多选渲染，即使漏写也不会答不对，但构建仍会对漏写告警）；判断题写两个 `<li>`（正确 / 错误）；选项放在题干之后、答案块之前，**题干里不要再重复 A/B/C/D**。**缺 `data-answer` 或字母超出选项数属于结构硬错误，普通构建直接报错退出（退出码 1）**。
- 摘要固定写 `答案与解析`（不要写“点击查看答案与解析”这类指令）；提交后作为解析标题显示。
- 答案必须写到“看完能自己订正”的程度，不能只给字母；选择题的解析仍要说明为什么。
- 配色：自测题块整体**天蓝色系**（9% sky 淡蓝底 + 左侧 3px 蓝竖条；`Q1` 题号、题型徽章、`答案与解析` 标题与选项高亮都是蓝色），与真题及讲解的暖黄块一眼区分；块里不要再嵌 `.past-q`。
- 题型徽章建议：`单选`、`多选`、`判断`、`填空`、`简答`、`计算`、`编程`、`综合`（用 `badge soft`）；变式或难点可用 `<span class="badge warm">变式</span>` / `<span class="badge warm">拔高</span>`。
- 每个知识点 **1–4 题**（速览 1–2 / 标准 2–3 / 加强 3–4），最后一题尽量仿照真题风格或为「只改一个条件」的变式题。
- 提交后才能看到答案；打印时答案全部显示、作答控件隐藏。

## 7. 速记卡（仅 `pages/cards.html` 使用）

```html
<div class="fc-grid">
  <div class="fc" data-kp="kp-3-1-1">
    <div class="fc-q">栈和队列的根本区别？</div>
    <div class="fc-a">栈是 LIFO（后进先出），只在栈顶操作；队列是 FIFO（先进先出），队尾入队、队头出队。</div>
  </div>
  <div class="fc" data-kp="kp-3-2-1">
    <div class="fc-q">循环队列判满的两种做法</div>
    <div class="fc-a">① 牺牲一个单元：(rear+1)%m == front；② 加 size 计数：size == m。</div>
  </div>
</div>
```

- **`data-kp` 必填**：写这张卡对应的知识点 id（`outline.json` 里的 id，如 `kp-3-2-1`）。缺了或写错，构建会警告，卡片不会出现跳转按钮。
- 卡片展开/收起、以及每张卡右下角自动生成的「**去教程 →**」按钮（跳到对应知识点并高亮）都由脚本处理，不需要额外代码；点击跳转按钮不会展开/收起卡片。
- 卡片左下角的小字「点击查看答案 / 点击收起」由模板伪元素生成：**默认隐藏，鼠标悬停卡片（或键盘聚焦到卡片内按钮）时才显示**；不要自己在卡片里手写这类说明。
- 打印时答案全部展开，跳转按钮和悬停小字自动隐藏。

## 8. 考频分析页：参考的试卷 + 知识点分值扇形图（仅 `pages/analysis.html` 使用）

页面只有两个空容器，内容由模板按 `outline.json` 根 `analysis` 自动渲染（字段含义见 `exam-analysis.md` §5）：

```html
<h2>参考的试卷</h2>
<div data-paper-list></div>

<h2>知识点分值占比</h2>
<div data-score-pie></div>
```

- **`[data-paper-list]`** ← `outline.analysis.papers`（`[{name, tag?, note?}]`）：渲染成卡片网格；`tag` 是名称旁的小胶囊（`本校` 品牌色、含「外部/外校/非本校」用暖色），`note` 靠右灰字。**不要在里面手写内容**；不写导语、`table`、来源行。
- **`[data-score-pie]`** ← `outline.analysis.shares`（`[{kp, pts}]`，`kp` 为真节点 id）+ `analysis.totalPts`（全卷折算总分）：渲染环形图，百分比一律按 `totalPts` 计算；未涵盖差额自动画成灰色不可跳转的「其他（本教程未涵盖）」扇区并显示其百分比；**圆环中心显示覆盖率**（已列知识点百分比之和，如 `83.8%`）+ 小字「覆盖率」；右侧图例每项显示知识点标题与百分比（悬停看分值），点击带 `kp` 的扇区或图例项跳到对应知识点并高亮（「其他」项不可点击）。
- 颜色由 `.pie-c1`…`.pie-c8` 控制（映射到主题变量 `--brand / --sky / --warm / --good / --violet / --hot` 及两个混色），明暗主题自动适配；超过 8 项循环使用。
- 数据为空时显示空占位提示（`an-empty`）；构建脚本在 `papers` / `shares` 与宿主不匹配时给出警告。
- 旧的 `.bars` 横向条形图样式已从模板删除，不要再用；考频分析页也不再写表格、结论段、题型分值分布或复习优先级。

## 9. 表格

```html
<div class="table-wrap">
<table>
  <thead><tr><th>考点</th><th>出现年份</th><th>题型</th><th>重要度</th></tr></thead>
  <tbody>
    <tr><td>二叉树的遍历</td><td>2022 / 2023 / 2024</td><td>选择、计算</td><td><span class="stars" role="img" aria-label="重要程度 4/5 星"><span class="star on">★</span><span class="star on">★</span><span class="star on">★</span><span class="star on">★</span><span class="star">★</span></span></td></tr>
  </tbody>
</table>
</div>
```

## 10. 图示（内联 SVG）

节点里的图示放在 `.plain` 内或紧随 `.plain` 之后（不另加 `figure` 等白名单外标签）：

```html
<svg viewBox="0 0 320 110" width="320" role="img" aria-label="入栈示意">
  <rect x="40" y="30" width="36" height="50" fill="none" stroke="var(--brand)" stroke-width="1.5"/>
  <rect x="80" y="50" width="36" height="30" fill="var(--brand)" stroke="var(--ink)" stroke-width="1"/>
  <line x1="150" y1="45" x2="125" y2="45" stroke="var(--ink)" stroke-width="1.5"/>
  <text x="165" y="49" font-size="12" fill="var(--ink)">入栈在栈顶</text>
</svg>
```

SVG 安全白名单（构建器与桥接共同硬校验）：

- **允许标签**：`svg, g, path, circle, ellipse, rect, line, polyline, polygon, text, tspan`。
- **允许属性**：`viewBox, width, height, x, y, cx, cy, r, rx, ry, x1, y1, x2, y2, dx, dy, points, d, fill, stroke, stroke-width, stroke-linecap, stroke-linejoin, stroke-dasharray, transform, text-anchor, font-size, dominant-baseline, aria-label, role`。
- **禁止**：`style` 属性、`class` 属性、`href`/`xlink:href`、`on*=` 事件属性，以及 `foreignObject` / `image` / `use` / `script` / `a` 标签和外部 `url(http…)` 引用。
- 颜色用 `var(--brand)`、`var(--ink)`、`var(--muted)`、`var(--line)` 等主题变量或 `currentColor`，不要写死黑白；文字 `font-size ≥ 12`，宽度 ≤640。SVG 整棵子树不计入正文字数。非节点文档页若要图注可直接写一句 `<p>`。

## 11. 其他小元素

```html
<span class="badge soft">题型</span> <span class="badge warm">变式</span>
<mark>高亮关键词</mark> <code>i = i + 1</code>
```

代码块用 `<pre><code>`（算法题、伪代码、C 语言片段）。徽章只用 `badge soft` 和 `badge warm`。

## 12. 抢分路径数轴（仅 `pages/guide.html` 使用）

```html
<div class="score-axis" data-score-axis></div>
```

- 容器自己就是横向滚动的数轴外壳；**不要在里面手写内容**，脚本按 `outline.json` 的 `scorePath` 生成整条数轴（`kp`、`pts` 的含义见 `writing-guide.md` §三.4）。
- 渲染效果：从左到右的横轴（末端带箭头），每个知识点一个刻度点：轴上方只写**知识点标题**，轴下方只写**分数胶囊**（`pts`）；**不显示编号、tag、note**；点任意知识点会跳到教程对应位置并高亮。
- **节标题 `<h2>抢分路径</h2>` 之外什么都不写**：不写导语段落、不写材料来源行、不写"点击可跳转"之类的提示。打印时自动折行、隐藏轴线，只留标题与分数。
- 配置缺失或 `kp` 写错时，构建会警告并在页面上显示空占位提示。

## 13. 问号帮助按钮（操作提示统一入口）

任何区域需要解释"怎么点/怎么导出"时，不要写引导段落或 `.lead`，而是在该区域右上角放一个 `?` 按钮，**鼠标悬停时自动弹出气泡**（无需点击；触屏/键盘点击或聚焦也能打开）：

```html
<button type="button" class="help-btn" aria-label="查看说明" aria-expanded="false"
  data-help="第一行说明。&#10;第二行说明。">?</button>
```

- 模板自带的 `.km-top`（知识树地图右上角）、提问弹窗头部、疑问本头部已经有？，**不用重复添加**。
- 气泡 `.help-pop` 由全局脚本定位在按钮下方（空间不够则上方）；鼠标移开按钮约 0.22 秒后收起（移入气泡本身不会收起，方便阅读）；点别处、Esc、滚动或缩放也会关闭；`data-help` 里的换行写 `&#10;`。
- **文案要短**：`data-help` 最多 2 行（`&#10;` 分行），每行尽量 ≤ 24 字；只说「点哪 → 会怎样」，不写背景长句。超过 2 行就删到 2 行。
- 打印时按钮隐藏。

**正文某一节要配操作说明时**（例如指南页「怎么用」）：把节标题包进 `.sec-head`，问号放标题行最右，可见正文只留内容/例子：

```html
<div class="sec-head">
  <h2>怎么用</h2>
  <button type="button" class="help-btn" aria-label="查看使用说明" aria-expanded="false"
    data-help="地图 → 点节点看未掌握清单，点条目跳教程。">?</button>
</div>
```

- `.sec-head` 自带与 `h2` 相同的上下间距，标题在左、`?` 顶到行尾；`data-help` 里用 `&#10;&#10;` 分段。
- 指南页「怎么用」的提问/重写流程由正文 `.howto` 例子讲（§14.1），`?` 只留这一句地图提示，不重复写流程。
- 页面级/节级都不再写 `<ol class="steps">` 式操作清单。

## 14. 图示版用法示例（`.howto`，仅指南页「怎么用」使用）

用并排卡片把流程演一遍，替代成段的文字说明。指南页「怎么用」放两个 `.howto`：**主线是「读到卡住 → 立即提问 → 教材针对性重写」四步**（`.howto.howto-flow`，见 14.1）；掌握度进度条（40/70/100）放它后面、`<h3>进度条怎么涨</h3>` 之下当次要说明（见 14.2）。

### 14.1 主线：提问 → 重写（四步，`.howto.howto-flow`）

```html
<div class="howto howto-flow" role="img" aria-label="例子：读 1.2 时间复杂度时卡在「3n 为什么能写成 O(n)？」，别硬往下看；点右下角「✎ 提问」或标题旁「我有疑问」，选「为什么这样做」记进疑问本；在疑问本点「更新教材」等几秒，这一节连同下面两代被重写，顶部出现「已按你的疑问重讲 · 为什么这样做 · 第 2 版」。">
  <div class="howto-steps">
    <div class="howto-step">
      <div class="howto-k"><b>①</b> 读到卡住，马上问</div>
      <span class="howto-loc">1.2 时间复杂度</span>
      <div class="howto-q">3n 为什么能写成 O(n)？</div>
      <div class="howto-note">别硬往下看，停在这一句</div>
    </div>
    <span class="howto-arrow">→</span>
    <div class="howto-step">
      <div class="howto-k"><b>②</b> 当场记进疑问本</div>
      <div class="howto-chips"><span class="howto-chip">✎ 提问</span><span class="howto-chip">为什么这样做</span></div>
      <div class="howto-note">点右下角「✎ 提问」或标题旁「我有疑问」</div>
    </div>
    <span class="howto-arrow">→</span>
    <div class="howto-step">
      <div class="howto-k"><b>③</b> 点「更新教材」</div>
      <div class="howto-chips"><span class="howto-chip">疑问本</span><span class="howto-chip">更新教材</span></div>
      <div class="howto-note">不用导出、不用发回，等几秒</div>
    </div>
    <span class="howto-arrow">→</span>
    <div class="howto-step final">
      <div class="howto-k"><b>④</b> 这一节被重写</div>
      <div class="howto-banner"><b>已按你的疑问重讲</b><em>我懂了</em><small>为什么这样做 · 第 2 版</small></div>
      <div class="howto-note">这一节和下面两代一起改写，先答你卡住的那句</div>
    </div>
  </div>
  <div class="howto-foot">读懂的地方照常往下学；卡住的地方<b>当场问</b>——你问的那一节连同下面两代都会被重写，问得越具体，重讲越对准你。</div>
</div>
```

- 四步固定：① 读到卡住，马上问 → ② 当场记进疑问本 → ③ 点「更新教材」（疑问本底部主按钮，点一下当场重写，不用导出/发回）→ ④ 这一节被重写。换成本书一个真实节点、读者在该节点最可能卡住的一句**原话**（短、口语、带问号）以及弹窗里会选的疑问类型（`没看懂定义 / 缺前置知识 / 为什么这样做 / 例子没看懂 / 符号/术语看不懂 / 考试怎么考`，与模板提问弹窗的 chip 一致）。
- 卡 1：`.howto-loc` 节点名小胶囊 + `.howto-q` 原话气泡（引号由伪元素生成，文字里**不要再加引号**）+ `.howto-note` 一句「别硬往下看，停在这一句」。
- 卡 2 / 3：`.howto-chips` 里放 1–2 个 `.howto-chip`（卡 2 = 入口「✎ 提问」+ 选中的疑问类型；卡 3 = 「疑问本」+「更新教材」），`.howto-note` 写清楚点哪里（卡 2「点右下角「✎ 提问」或标题旁「我有疑问」」、卡 3「不用导出、不用发回，等几秒」）。
- 卡 4（`final` 绿卡）：`.howto-banner` 预览重写后的节点横幅——`<b>` 写「已按你的疑问重讲」、`<em>` 写「我懂了」、`<small>` 写「疑问类型 · 第 N 版」；**`<small>` 里的疑问类型必须与卡 2 胶囊一致**；`.howto-note` 写「这一节和下面两代一起改写，先答你卡住的那句」。
- 脚注固定强调「卡住的地方**当场问**——你问的那一节连同下面两代都会被重写，问得越具体，重讲越对准你」，`<b>` 标在「当场问」。
- 整块加 `role="img"` + 完整 `aria-label`（把四步读出来）。`.howto-flow` 自带响应式：≤1160px 改 2×2 网格并隐藏箭头（靠 ①②③④ 看顺序），≤560px 单列；打印不跨页。

### 14.2 次要：进度条怎么涨（三步 `.howto`，放在 `<h3>进度条怎么涨</h3>` 下）

用三张并排的进度卡演示同一节知识点的掌握度怎么涨（0 → 40 → 70 → 100）：

```html
<div class="howto" role="img" aria-label="例子：读 1.2 时间复杂度，点看完到 40%，勾理解了到 70%，自测两题做对到 100%；只点看完成不了，停在 40%。">
  <div class="howto-steps">
    <div class="howto-step">
      <div class="howto-k"><b>①</b> 先读完这一节</div>
      <div class="howto-pct-row"><span class="howto-pct">40%</span><span class="howto-title">1.2 时间复杂度</span></div>
      <div class="howto-bar"><i style="width:40%"></i></div>
      <div class="howto-chip">看完 ✓</div>
      <div class="howto-note">点标题旁的「看完」→ +40</div>
    </div>
    <span class="howto-arrow">→</span>
    <div class="howto-step">
      <div class="howto-k"><b>②</b> 再弄懂它</div>
      <div class="howto-pct-row"><span class="howto-pct">70%</span><span class="howto-title">1.2 时间复杂度</span></div>
      <div class="howto-bar"><i style="width:70%"></i></div>
      <div class="howto-chip">理解了 ✓</div>
      <div class="howto-note">勾「理解了」→ +30</div>
    </div>
    <span class="howto-arrow">→</span>
    <div class="howto-step final">
      <div class="howto-k"><b>③</b> 自测做对</div>
      <div class="howto-pct-row"><span class="howto-pct">100%</span><span class="howto-title">1.2 时间复杂度</span></div>
      <div class="howto-bar"><i style="width:100%"></i></div>
      <div class="howto-chip">自测 2/2 ✓</div>
      <div class="howto-note">两题做对 → +30</div>
    </div>
  </div>
  <div class="howto-foot">只点「看完」就停手 → 停在 <b>40%</b>；三步齐了，侧栏、章节页头和「知识树地图」的进度条一起涨到 100%。</div>
</div>
```

- 三步固定：① 看完 **40%** → ② 理解了 **70%** → ③ 自测 2/2 做对 **100%**；换成本书真实节点名、按真实自测题数写分子分母（2 题全对才是 2/2），加成 40/30/30 不变。
- 每步五件套：`.howto-k`（编号 + 短标题）→ `.howto-pct-row`（大号百分比 + 右侧行内节点名）→ `.howto-bar`（`<i style="width:N%">` 的宽度必须等于该步百分比）→ `.howto-chip`（动作胶囊）→ `.howto-note`（一句加法说明）。
- 最后一步的卡片加 `final`（绿色边框/进度条/胶囊）；步间用 `<span class="howto-arrow">→</span>`；整块加 `role="img"` + 完整 `aria-label`（把三步和「只点看完停在 40%」读出来）。
- 窄屏（≤980px）自动竖排、箭头转 ↓；打印时整块不跨页。
- 两个 `.howto` 都不写 `<ol class="steps">` 操作清单：操作入口只在 14.1 里以例子出现，节标题 `?` 只放地图提示，不再重复讲提问流程。

## 15. 真题及讲解（`.past-q`）

知识点节点的三块之一（另两块是知识点正文、`.quiz-item` 自测）。**先作答，再看答案**：选择题由读者点选并提交后判对错、非选择题由读者点「答案解析」后，模板才显示答案解析区；打印时始终显示答案、隐藏作答控件。**答案解析格式与第 6 节自测题完全一样**（`details.quiz-a` → `.answer` → `.ans-key` + 分行 `<p>`），只有外层卡片（暖黄底、`.pq-src` 来源行）与自测不同：

非选择题（填空 / 简答 / 计算 / 算法设计…，模板只放一个「答案解析」按钮）：

```html
<div class="past-q">
  <div class="pq-src">真题 · 2024 期末 A 卷 · 计算（示例）</div>
  <p class="pq-q">求下面代码的时间复杂度：<code>for (i = 1; i &lt;= n; i = i * 2) x++;</code></p>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer">
    <p><span class="ans-key">答案：$O(\log n)$</span></p>
    <p>解析：$i$ 每次翻倍：$1, 2, 4, \dots$ 到 $n$ 约 $\log_{2} n$ 次。</p>
    <p><strong>采分点</strong>：写出「每次翻倍」→ 次数 $\log_{2} n$ → 去底数写 $O(\log n)$。</p>
  </div></details>
</div>
```

选择 / 判断（把选项写成 `.q-opts`，模板让读者点选并自动判对错）：

```html
<div class="past-q">
  <div class="pq-src">真题 · 2024 期末 A 卷 · 选择（示例）</div>
  <p class="pq-q">以下哪一项<b>不是</b>算法的特性？</p>
  <ol class="q-opts" data-answer="D">
    <li>有穷性</li>
    <li>确定性</li>
    <li>可行性</li>
    <li>可读性</li>
  </ol>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer">
    <p><span class="ans-key">答案：D</span></p>
    <p>解析：算法的五个特性是有穷性、确定性、可行性、输入、输出；可读性是对程序的要求，不是算法必须满足的特性。</p>
  </div></details>
</div>
```

- `.pq-src`：来源行。真题写材料真实出处（`真题 · 2024 期末 A 卷 · 选择`，没年份就不写年份，如 `真题 · 期末复习卷 · 选择`）；仿写统一写 `仿写 · 高频题型 · 选择` 或 `仿写 · 选择`，**不带年份、学校或卷别**（带「仿写」又含年份构建告警）。**绝不编造年份/题号**。
- `.pq-q`：题干（可含 `<code>`、`<sup>` 与 LaTeX）；**选择题不要把 A/B/C/D 塞进题干**，用下面的 `.q-opts`。
- `.q-opts`：与自测题同一写法——`<ol class="q-opts" data-answer="正确字母">`，每个选项一个 `<li>`，不手写字母；多选写 `data-multi="1"` 且 `data-answer="AC"`；判断题写「正确 / 错误」两个 `<li>`。**缺 `data-answer` 或字母越界为结构硬错误，普通构建直接失败**。
- **答案解析区（`.quiz-a` / `.answer` / `.ans-key`，与自测题完全相同）**：第一行 `<p><span class="ans-key">答案：…</span></p>` 只放简短最终答案（`.ans-key` 为绿色加粗字；证明题可写 `结论：…`），随后 `<p>解析：…</p>` 写「怎么得到」，真题可再加 `<p><strong>采分点</strong>：…</p>`。解析绝不能跟在 `.ans-key` 所在的同一个 `<p>` 里（**不要再用 `.pq-key` 或把解析塞进 `.ans-key` 段**）。读者作答前隐藏，不需要自己写按钮：没有 `.q-opts` 时只放一个「答案解析」按钮；有 `.q-opts` 时加「提交答案」并自动判分。
- 配色：真题块整体**暖黄色系**（10% warm 淡黄底 + 左侧 3px 琥珀竖条，`.pq-src` 来源行用暖黄字），与自测题的天蓝块一眼区分；答案区内部样式与自测题一致（`答案与解析` 小标题 + 绿色加粗 `.ans-key` + 墨色解析正文）。
- 每个节点 **1–2 个** `.past-q`；节点只允许白名单内的组件与 class（见 `writing-guide.md` §一），§17 列出的已废弃类一律不要用。


## 16. 模拟卷页（`pages/mock.html`）专用约定

模拟卷是 `group: "冲刺"` 的普通 `doc` 页面，**直接复用第 6 节的 `.quiz-item` 结构**（不要自己写按钮、`<details>` 改 div 或 `data-ans-ready`），每个 `.quiz-item` 写 `data-kp` 指向保留节点。**选题不由 agent 新编**：优先整题抽取往年真题中**未在本教程节点 `.past-q` / `.quiz-item` 用过**的题（构建按规范化题干查重告警），真题不够时按高频重点从课后习题 / 课件 / 作业题中选补足并如实标注（如题干末注「（课后习题）」），仿写来源绝不编年份：

```html
<h2>一、选择题（每题 5 分，共 20 分）</h2>
<div class="quiz-item" data-kp="kp-2-1">
  <div class="quiz-q"><span class="qn">1</span><span class="badge soft">选择</span> 题干…</div>
  <ol class="q-opts" data-answer="B">
    <li>选项一</li><li>选项二</li><li>选项三</li><li>选项四</li>
  </ol>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：B</span></p><p>解析：写清判断过程…</p></div></details>
</div>
```

- `enhanceQuiz()` 会自动识别不在 `.kp` 里的 `.quiz-item` / `.past-q` 并挂作答控件；模板的 mock 分支把作答结果只记在模拟卷页面内，不读写章节 `quiz` 掌握度。
- 做错（选择判错后唯一的「记到疑问本」按钮，或非选择题自评「做错了，记到疑问本」）会以该题的 `data-kp` 为节点 id 记入疑问本（`type: "自测做错"`，正文前缀 `模拟卷做错：`）。
- 另：侧栏页头副标题 `outline.tagline` 默认为空（模板 `.brand-sub:empty` 自动隐藏），默认不要再写「真题导向 · 从零学起」之类副标题。

## 17. 已废弃勿用清单（只列名称，不提供代码样例）

以下类名、标签或旧格式**不要再写进教程片段**（构建器安全/结构硬门禁或教学警告会拦截，或已被新格式替代）：

- 旧提示与卡片：`.lead`（手写导语）、`.callout`（含 `intuition / analogy / tip / warn / mistake / exam` 变体）、`.card`、`.card-title`、`.source`。
- 旧答案胶囊：`.pq-key`、`.pq-a`（统一改为 `.quiz-a` + `.answer` + `.ans-key`，且 `.ans-key` 独占一个 `<p>`、解析另起 `<p>`）。
- 越界徽章与小字：节点内 `badge good`、`badge hot`、`small`、`divider`（节点白名单只有 `badge soft`、`badge warm`；数学上下标用 `<sub>`/`<sup>` 或 LaTeX）。
- 旧图表与多余标签：`.bars`（横向条形图，考频页只用 `data-score-pie`）、节点内的 `<h1>/<h2>/<h3>`、`<a>`、`<button>`、`<img>`、`<figure>`、`<figcaption>`，以及任何页面手写的 `<script>`、`<style>`、`on*=` 事件属性。
- 指南页多余模块：考试信息表格、考试日期说明、`.lead` 导语与裁剪说明（指南页只保留两个 `.howto` + `data-score-axis` 数轴容器）。

## 18. 知识点可选演算块与跨章串讲页（`pages/synthesis.html`）

理工科结构连接、地址切分、时序流程或多步演算节点，在四段式（`ol.memlist` / 折叠证明）之后、首个 `.past-q` 之前放**一个**主演算/图示块（图表文字不计入正文字数下限统计，但仍须过安全 SVG 与 class 白名单；下例同时列出 SVG 与表格两种可选样式供挑选，不必同节全放）：

```html
<p><strong>必记</strong>：</p>
<ol class="memlist"><li><span class="mem-tag">公式</span>主存块内地址位数 = <span class="fml">$\log_2$</span> 块大小（字节编址）。</li></ol>
<svg viewBox="0 0 480 56" width="480" height="56" role="img" aria-label="主存地址切分">
  <rect x="10" y="12" width="200" height="30" fill="var(--brand-soft)" stroke="var(--brand)"/>
  <rect x="210" y="12" width="110" height="30" fill="var(--panel)" stroke="var(--brand)"/>
  <rect x="320" y="12" width="140" height="30" fill="var(--brand-soft)" stroke="var(--brand)"/>
  <text x="110" y="32" text-anchor="middle" font-size="13" fill="var(--ink)">标记 Tag</text>
  <text x="265" y="32" text-anchor="middle" font-size="13" fill="var(--ink)">组号</text>
  <text x="390" y="32" text-anchor="middle" font-size="13" fill="var(--ink)">块内地址</text>
</svg>
<table><thead><tr><th>步骤</th><th>操作</th></tr></thead><tbody>
  <tr><td>1</td><td>按块大小求低地址位数</td></tr>
  <tr><td>2</td><td>按路数或组数求组号位数，剩余高位作 Tag</td></tr>
</tbody></table>
```

跨章串讲页是可选文档页（`outline.json` 中写 `{"id": "synthesis", "kind": "doc", "group": "串讲", "title": "跨章主链路与大题模板", "file": "pages/synthesis.html"}`，排在 `mock` 前）。页面用 `<h2>` 分主链路与题型模板，含安全内联 SVG 与 `<table>`，不写 `.lead`、不放 `.quiz-item`（否则构建告警）：

```html
<h2>主线 1：一条指令从取指到写回</h2>
<p>对应知识点：数据通路（kp-5-1）→ 控制器（kp-5-2）→ 异常中断（kp-5-3）。</p>
<svg viewBox="0 0 480 60" width="480" height="60" role="img" aria-label="取指到执行链路">
  <rect x="10" y="14" width="90" height="30" fill="var(--brand-soft)" stroke="var(--brand)"/>
  <text x="55" y="34" text-anchor="middle" font-size="12" fill="var(--ink)">IF 取指</text>
  <rect x="120" y="14" width="90" height="30" fill="var(--brand-soft)" stroke="var(--brand)"/>
  <text x="165" y="34" text-anchor="middle" font-size="12" fill="var(--ink)">ID 译码</text>
  <rect x="230" y="14" width="90" height="30" fill="var(--brand-soft)" stroke="var(--brand)"/>
  <text x="275" y="34" text-anchor="middle" font-size="12" fill="var(--ink)">EX 执行</text>
</svg>
<table><thead><tr><th>环节</th><th>谁在工作</th><th>最容易丢分的点</th></tr></thead><tbody>
  <tr><td>取指</td><td>PC 送地址、存储器读指、PC 自增</td><td>把 PC 自增值写成 1 而不是指令字节长</td></tr>
  <tr><td>执行</td><td>ALU 运算、数据存储器读写</td><td>漏掉 Load/Store 的地址加法</td></tr>
</tbody></table>
```
