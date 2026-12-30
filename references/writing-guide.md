# 教程写作规范（规则母本 · SSOT）

读者画像：非学霸、距离考试 1–14 天、目标是及格到中上、时间有限。写作标准：**先按「动机 → 直觉 → 机制 → 形式 → 边界 → 落点」把原理讲透，再落到做题拿分**；讲透不是讲全，删掉不影响判断的枝节，但不靠省略关键推理换篇幅，也不靠堆图表垫字数。

> **单一事实源（SSOT）说明**：本文件是全 skill 写作与片段规则的**唯一手写母本**。下方 §一「硬规则速查区」与 §五「在线重写 agent 规则区」由 `scripts/sync_rules.py` 自动同步到 `SKILL.md` 和 `tutor_bridge.py`（`AGENT_PROMPT_RULES`）。**不要手改同步目标文件里的标记区块**；改规则只改这里，然后运行 `python scripts/sync_rules.py`（自检用 `--check`）。

## 一、贯穿全书的硬规则速查（SSOT 母本）

<!-- SSOT:QUICK_RULES:START -->
- **三块结构固定**：每个进树知识点片段（`nodes/kp-*.html`）只有三块，顺序固定：① 知识点正文（四段式 + 可选演算/图示块）→ ② 真题及讲解 `<div class="past-q">`（1–2 道）→ ③ 自测题 `<div class="quiz-item">`（`skim` 1–2 道 / `standard` 2–3 道 / `deep` 3–4 道）。标题、五星、徽章、掌握度、提问按钮由脚本生成，源码不写。**进树的 1★ 节点同样写完整三块（`mode` 走 `skim`）**；0 级了解与战略放弃项进 `dropped`（不进知识树、不出正文、不出速记卡、不出模拟卷，可在 `dropped[].note` 写一句背景速览显示在放弃清单页）。
- **讲解透彻度六要素（只约束知识点正文，不碰真题/自测）**：①动机（先说它解决什么矛盾）→ ②直觉与具体数字（先给最小整数/物件算例再抽象一般规则，符号逐项释义含含义/取值/单位）→ ③机制逐步（每步写「做什么 / 为什么 / 怎么验」，禁「显然 / 易知 / 同理可得 / 直接得」）→ ④形式化与适用前提 → ⑤边界、类比失效处与至少 1 条高频易错（`mem-tag` 可用「易错」「边界」）→ ⑥考场落点与自检。四段式内部分工与 10 条自检清单见 §二 §2.4。
- **知识点四段式（顺序不可换，允许两项「有才写」）**：① `<div class="terms">` 专有名词逐个解释（**本节有新名词才写；零新名词时直接省略 `.terms`，不留空框、不重复解释前文已讲名词**）→ ② `<p><strong>概念联系</strong>：…</p>`（**3–6 句机制主线：先动机 → 再因果链 → 再与父主题/先修节点的衔接 → 最后点出本节易混淆点；缺前置知识时把衔接补在这里，不另开前置补丁块或开场导语**）→ ③ `<p><strong>必记</strong>：</p>` + `<ol class="memlist">` → ④ 定理旁证明按钮（定理句紧随 `.theorem` 包 `<details class="proof"><summary>证明</summary><div class="proof-body">…</div></details>`，嵌在 `<li>` 内定理旁）。节点正文**严禁开场导语、`.lead`、章节概述**。
- **可选演算/图示块（在四段式后、首个 `.past-q` 前）**：可放简洁内联 `<svg>`、`<table>` 步骤/对比表（如逐步余数表、地址切分表）、`<div class="formula fml">$$...$$<span class="formula-note">…</span></div>` 主公式或 `<ol class="steps">` 流程；**理工科涉及结构连接、地址切分、时序流程、多步演算或多方案对比的节点至少用一种**，并配一句点明怎么看图/表；纯概念辨析节点可省略。步骤/对比表须给出「这一步做什么 / 为什么 / 怎么验」的信息（可合并为两列），公式框配一句「先看哪个量、代入什么具体数」；**图表与正文互相自洽，不得只靠表格或公式框垫篇幅**。
- **名词块 `.term` 内部固定四行**：`<div class="term-hd"><span class="def">名词</span></div>` → `<div class="quote">源教材原话</div>`（不加「教材：」、不包外层「」引号、逐字照抄不润色；教材未单列定义的辅助名词用 `<div class="quote usage">` 如实写上下文用法与页码出处，**严禁伪造成原话**）→ `<div class="sym">符号：<span class="fml">$...$</span>（说明各记号含义，复合符号拆开讲）</div>` → `<div class="plain">…</div>`。`quote` 长定义用 `<div class="qline">`、`<div class="clause">`、`<div class="qformula">` 分行，不挤成一坨。**同一概念全册只解释一次；命名定理与命名公式（如 Lagrange 定理、Pólya 定理）不在 `.terms` 解释，放第③段必记完整陈述。**
- **`.plain` 以「让人懂」为目的，方法不固定**：先用一句大白话点破，随后**按需**给具体小例子（写「例：…」，写清对象、输入、单位与正负号方向）或**图示**（简洁内联 `<svg>` 或对比小表，并说明看图要抓什么）；打了比方就补一句**类比在哪里不成立**。不强制每个名词都带例子或图；举例文字计入字数预算，SVG 图示不计字数。
- **作答与答案格式（真题、自测完全一致）**：选择题/判断题写 `<ol class="q-opts" data-answer="C">`（每个选项一个 `<li>`，不手写字母、题干不重复 A/B/C/D；多选写 `data-multi="1"` 且 `data-answer="AC"`——前端已对答案长度 >1 自动按多选兜底，但漏写构建仍告警；判断写「正确 / 错误」两项）。非选择题**不写选项**，模板只给「答案解析」按钮。答案区统一写 `<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：…</span></p><p>解析：…</p></div></details>`（真题可再加 `<p><strong>采分点</strong>：…</p>`）。**`.ans-key` 只包简短最终答案并独占 `<p>`，解析另起 `<p>`**；禁用旧 `.pq-key`。
- **来源 `.pq-src` 与「不编年份」**：真题写材料真实出处，如 `真题 · 2024 期末 A 卷 · 计算`（材料没年份就不写年份，如 `真题 · 期末复习卷 · 选择`）；仿写统一写 `仿写 · 高频题型 · 选择` 或 `仿写 · 题型 · 填空`，**不带任何年份、学校或 A/B 卷别**（带「仿写」又含年份构建告警）；课后习题标 `课后习题 · 教材第 X 章`（按真实章节，不编页码）。
- **节点禁用项与白名单**：禁 `.lead`、`.callout`、`.card`、`.source`、`.pq-key`、`<h1>/<h2>/<h3>`、`<a>`、`<button>`、`<img>`、`<script>`、`<style>`、`<iframe>`、任何 `on*=` 事件属性、外部 `http(s)://` 资源以及白名单外 class。可用 class：`def, quote, usage, sym, plain, term, term-hd, qline, clause, qformula, memlist, mem-tag, fml, formula, formula-note, terms, theorem, proof, proof-body, steps, grid2, past-q, pq-src, pq-q, quiz-item, quiz-q, qn, quiz-a, answer, ans-key, q-opts, badge, soft, warm`。
- **机器门禁分层**：普通构建遇到安全/结构错误（`script/style` 等禁用标签或 `on*=`、标签不平衡、缺 `.ans-key`/`.quiz-a` 答案块、`data-answer` 缺失或越界、节点禁用标签、白名单外 class、不安全 SVG）**直接 BuildError 退出码 1，不产出坏 HTML**；教学规范问题（题量、四段式顺序、`.term` 内序、字数下限或自定义区间、知识树扁平度、速记卡数、模拟卷查重、`scorePath` 数量等）给警告。**交付前必须跑 `python scripts/build_tutorial.py --src <src> --out <html> --strict` 达到退出码 0 且 `no warnings`**（`--strict` 遇警告退出码 2）。
- **篇幅与统一字数口径**：知识点正文只设下限、默认不设上限：`skim ≥80` / `standard ≥200` / `deep ≥300` 字；可用 `outline.json` 可选字段 `wordBudgets`（如 `{"standard": [200, 750]}`，上限写 `null` 不限）为特定课程自定义区间。统一算法：统计首个顶层 `.past-q` 或 `.quiz-item` 之前的正文（含 `.terms` 名词标题/原话/符号/`.plain`、概念联系、必记清单与可选演算块文字），**排除真题、自测、`<details class="proof">`、`<svg>`、`<table>` 与 `<div class="formula">` 整棵子树**；剥离 HTML 标签与 LaTeX 命令（`\frac` 等 `\单词`）后，**每个汉字计 1，每段连续英文字母/数字串（`[A-Za-z0-9]+`）计 1**，忽略标点空白。字数排除图表是为让演算不受篇幅挤压，**不是允许正文空洞**：解释文字必须自洽、图表只是辅助。低于下限或超出自定义上限给警告、`--strict` 拦截（桥接增量门禁也会因此拒绝提交）。每题讲解一般 40–120 字；**计算/推导/证明题须写完整代入与逐步过程（可用 `<table>` 分步列），不设上限**。
- **公式与分色**：公式统一标准 LaTeX，行内 `$...$`（套 `<span class="fml">$...$</span>` 强调），独立主公式 `<div class="formula fml">$$...$$<span class="formula-note">注释</span></div>`（注释放 `$$` 外）；术语名包 `<span class="def">`；`.fml` 与 `.def` 分色、不互相套嵌。公式由官方 CDN 的 MathJax 3.2.2（固定版本 + SRI 完整性哈希）渲染为矢量 SVG；首次渲染公式需联网，离线时正文、自测与解析仍可正常使用（公式显示 LaTeX 源码并提示联网刷新）。
- **外围页面从简（无导语、无重复操作说明）**：
  - **学习指南页 `pages/guide.html`**：正文**只有**「怎么用」的**两个 `.howto` 图示例子**（提问重写在前 `.howto.howto-flow`、进度条在后，HTML 直接抄 `references/html-components.md` §14.1 / §14.2，数字与 40/30/30 一致）+ `<h2>抢分路径</h2><div class="score-axis" data-score-axis></div>`。**不放考试信息表格、不显示考试日期/考试信息说明、不写 `.lead` 或裁剪说明**（`examDate` 只是 `outline.json` 内部字段）。`scorePath` 4–8 项 `{kp, pts}` 指向保留节点。
  - **考频分析页 `pages/analysis.html`**：只有两个空容器 `<h2>参考的试卷</h2><div data-paper-list></div>` 与 `<h2>知识点分值占比</h2><div data-score-pie></div>`，数据全在 `outline.analysis`。
  - **速记卡页 `pages/cards.html`**：按章 `<h2>` + `<div class="fc-grid">` 分组，**每章 2–6 张、总量 12–60 张**；每张 `<div class="fc" data-kp="kp-...">` 带有效保留节点 id，`fc-q` 问、`fc-a` 1–3 行答；内容与正文一致，0 级/dropped 不出卡；最后附「公式与结论表」`<table>`。不写导语或「点击翻面」说明。
  - **跨章串讲页 `pages/synthesis.html`（可选，理工科多章强关联课程推荐）**：`kind: "doc"`, `group: "串讲"`，排在 `mock` 前。写 2–3 条跨章主链路（各配一张安全内联 SVG + 分环节 `<table>` 并标注对应知识点 id）与 4–6 类真题大题模板（已知条件 → 分几步算 → 常见丢分点）。不写导语、不放 `.quiz-item`、不重复节点正文；页面须同时含 SVG 与表格，否则构建告警。
  - **模拟卷页 `pages/mock.html`**（`group: "冲刺"`，放在 `cards` 前）：**不由 agent 新命题**——优先整题整合往年真题，且**不得与各节点 `.past-q`、`.quiz-item` 已用题目重复**（构建器按规范化题干查重告警）；真题不足或没有真题时，按真题强调的高频重点从**课后习题 / 课件 / 作业题**中选补足（题干可注明「课后习题」等真实来源）。题型按真题/习题结构：理科「选择 → 填空 → 综合」，文科「选择 → 简答」（有论述/材料分析再加节）。每题 `<div class="quiz-item" data-kp="kp-...">` 带保留节点 id，题号 `.qn` 用连续数字 1, 2, 3…，答案块格式同自测，不写导语，一般 10–14 题满分 100 分；成绩不计入章节掌握度。
<!-- SSOT:QUICK_RULES:END -->

## 二、知识点节点写法详解与样例

### 2.1 三块怎么配合

| 顺序 | 区块 | 写法要点 |
|---|---|---|
| 1 | 知识点（四段式 + 可选演算块） | 有新名词写 `.terms`（否则省略）→ 概念联系（动机与因果主线，融前置衔接）→ 必记 `ol.memlist`（含适用条件与易错/边界）→ 定理旁折叠证明 →（可选）具体算例/步骤演算/SVG（带理由与验算） |
| 2 | 真题及讲解 `.past-q` | 1–2 题；优先真题原题，没真题时写仿写但来源如实写 `仿写 · 题型`；一般讲解 40–120 字、带「怎么下手」与采分点，计算/推导题写足代入与步骤 |
| 3 | 自测题 `.quiz-item` | `skim` 1–2 / `standard` 2–3 / `deep` 3–4 题；至少 1 道只改一个条件的变式（`badge warm`），题号 `Q1` 起连续 |

零基础要求：不写「显然」「易知」「同理可得」「直接得」而不解释；计算/推导类**先用最小整数算例走完整过程再抽象一般公式**，每步写清「做什么 / 为什么 / 怎么验」；模型补充材料里没有的结论在句末标「（补充）」，材料未给答案写「（材料未给出）」。文科按「要点 / 口诀 / 模板 / 思路」标签写，理科按「公式 / 定理 / 思路 / 易错 / 边界」标签写（`memlist` 每条只放一个要点，不拿分号串多个公式；公式/思路条附适用条件，每节至少 1 条「易错」或「边界」）。讲解自检清单见 §2.4。

### 2.2 标准节点样例

下面样例同时展示了：名词块用「一般例子」帮助理解（`.plain` 内「例：…」），以及题目答案区标准分行写法：

```html
<div class="terms">
  <div class="term">
    <div class="term-hd"><span class="def">顺序表</span></div>
    <div class="quote"><div class="qline">顺序表是在计算机内存中以数组形式保存的线性表，用一组地址连续的存储单元依次存储数据元素。</div></div>
    <div class="sym">符号：<span class="fml">$L[1..n]$</span>，其中 <span class="fml">$L$</span> 是表、<span class="fml">$n$</span> 是当前元素个数</div>
    <div class="plain">通俗：一排紧挨着的格子按顺序放数据。例：5 个座位连号坐人，第 3 个人就在 $L[3]$。</div>
  </div>
  <div class="term">
    <div class="term-hd"><span class="def">随机访问</span></div>
    <div class="quote usage">教材未单列定义，教材 2.1 节上下文用法：通过下标直接存取任意位置的元素。</div>
    <div class="sym">符号：<span class="fml">$O(1)$</span>，表示访问耗时与表长无关</div>
    <div class="plain">通俗：报下标就能一步拿到，不用从头数。</div>
  </div>
</div>
<p><strong>概念联系</strong>：想按下标一步拿到元素，就得让元素在内存里连续排开，首地址加下标偏移即可直接定位——这就是顺序表支持随机访问的原因。代价也来自这份连续：中间插删必须挪动后面的元素。注意「下标从 1 开始」是本教材约定，C 语言数组从 0 开始，读题先看编号约定。</p>
<p><strong>必记</strong>：</p>
<ol class="memlist">
  <li><span class="mem-tag">公式</span>在第 <span class="fml">$i$</span> 个位置插入需后移 <span class="fml">$n-i+1$</span> 个元素，平均移动 <span class="fml">$n/2$</span> 个，时间复杂度 <span class="fml">$O(n)$</span>。</li>
  <li><span class="mem-tag">思路</span>频繁按下标查选顺序表，频繁在中间插删考虑链表。</li>
  <li><span class="mem-tag">易错</span>插入用 $n-i+1$、删除用 $n-i$，两者相差 1；代入 $n=5, i=1$ 检验：表头插入移 5 个、表头删除移 4 个。</li>
</ol>
<ol class="steps">
  <li><strong>具体算例</strong>：5 个元素的顺序表 $L[1..5]$，在第 2 个位置插入新元素，需后移 $L[2]$ 到 $L[5]$ 共 4 个。</li>
  <li><strong>为什么</strong>：合法插入位置是 $1..n+1$，新元素占了第 $i$ 格，原来第 $i$ 到第 $n$ 格都得往后挪一格。</li>
  <li><strong>怎么验</strong>：代公式 $n-i+1=5-2+1=4$，与逐个数出的 4 个一致；边界 $i=n+1$ 时为 0，表尾追加不需挪动。</li>
</ol>
<div class="past-q">
  <div class="pq-src">真题 · 2024 期末 A 卷 · 填空</div>
  <p class="pq-q">长度为 $n$ 的顺序表，删除第 $i$ 个元素需前移____个元素。</p>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer">
    <p><span class="ans-key">答案：$n-i$</span></p>
    <p>解析：第 $i+1$ 到第 $n$ 个元素各前移一位，共 $n-i$ 个。</p>
    <p><strong>采分点</strong>：写对个数表达式 $n-i$（不写成 $n-i+1$，后者是插入后移数）。</p>
  </div></details>
</div>
<div class="quiz-item">
  <div class="quiz-q"><span class="qn">Q1</span><span class="badge soft">填空</span> 长度为 $n$ 的顺序表在表头插入一个元素，需后移____个元素。</div>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer">
    <p><span class="ans-key">答案：$n$</span></p>
    <p>解析：所有元素都后移一位；代入插入公式 $n-i+1$（表头 $i=1$）也得 $n$。</p>
  </div></details>
</div>
<div class="quiz-item">
  <div class="quiz-q"><span class="qn">Q2</span><span class="badge warm">变式</span> 在顺序表表尾（第 $n+1$ 个位置）插入一个元素，需后移几个元素？</div>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer">
    <p><span class="ans-key">答案：0 个</span></p>
    <p>解析：代入 $n-(n+1)+1=0$，表尾插入不用挪动旧元素，这就是在末尾追加最快的道理。</p>
  </div></details>
</div>
```

### 2.3 图像法：安全内联 SVG 图示规则

当名词/结构/变换用图比文字更直观时（如轨道作用、几何旋转、链表指针变化），可在 `.plain` 内或紧随 `.plain` 放一张简洁内联 `<svg>`：

- **允许标签**：`svg, g, path, circle, ellipse, rect, line, polyline, polygon, text, tspan`。
- **允许属性**：`viewBox, width, height, x, y, cx, cy, r, rx, ry, x1, y1, x2, y2, dx, dy, points, d, fill, stroke, stroke-width, stroke-linecap, stroke-linejoin, stroke-dasharray, transform, text-anchor, font-size, dominant-baseline, role, aria-label`（HTML 不区分大小写）。
- **严禁**：`script`、`foreignObject`、`image`、`use`、`a`、`style` 属性、`class` 属性、`href`/`xlink:href`、`on*=` 事件属性、外部 `url(http…)` 或 `javascript:` 引用。
- **配色与可读性**：颜色用主题变量 `var(--brand)`、`var(--brand-soft)`、`var(--ink)`、`var(--muted)`、`var(--line)`、`var(--warm)`、`var(--good)` 或 `currentColor`，**不写死黑白**；`viewBox` 写全、宽 ≤640，文字 `font-size ≥ 12`。图下或 `.plain` 里用一句话点明看什么；**SVG 子树内文字不计入正文字数**。

### 2.4 讲解透彻度：六要素、分档深度与自检清单

四段式的顺序与名称是全书骨架，**不改骨架，改每段的教学职责**：`.terms` 把名词讲清「是什么、为什么要有、在哪不成立」，概念联系讲清「动机与因果主线」，必记给「结论 + 条件 + 易错」，可选演算块给「具体例子 → 逐步推演 → 检验」。

| 要素 | 落点 | 必须写到的内容 |
|---|---|---|
| ① 动机 | 概念联系开头 | 没有它会遇到什么矛盾，它解决什么问题 |
| ② 直觉与具体数字 | `.plain`、演算块开头 | 先用最小整数/物理图像走一遍，写清对象、输入、单位、正负号；再抽象一般规则 |
| ③ 机制逐步与理由 | 概念联系中段、演算块步骤表 | 每步「做什么 / 为什么 / 怎么验」，禁用「显然 / 易知 / 同理可得 / 直接得」 |
| ④ 形式化与符号释义 | `.sym`、必记公式条 | 每个符号的含义、取值范围、单位与公式成立前提 |
| ⑤ 边界、失效处与易错 | 必记「易错」「边界」条、类比后一句 | 每节至少 1 条「学生常以为…其实是…」；类比须点明失效处；给出规则失效条件 |
| ⑥ 考场落点与自检 | 必记「思路」条、演算块末句 | 一句话说明怎么验算、题目怎么问就怎么下手 |

**分档深度**（默认仍只设下限、不设硬上限，下限数值见 §一）：

- `skim`：动机 + 核心机制 + 1 个具体例子 + 1 条易错，不展开推导。
- `standard`：完整六要素，具体整数算例走一遍，步骤带理由，覆盖边界。
- `deep`：六要素 + 失败路径/替代方法对比 + 多一步推导与自检。

**分层树衔接**：子节点在「概念联系」里用一句显式承接父主题/先修节点（如「承接 2.1 补码的位宽概念」），不重复解释前文已有名词；父节点讲「为什么这样设计」，子节点讲「具体怎么算、怎么避坑」。

**送出前 10 条自检**（写作 agent 与在线重写 agent 共用）：

1. 第一句是否说清「为什么需要它」，而不是直接甩定义？
2. 是否先给具体数字/物件再抽象公式？符号是否逐个解释含义与取值？
3. 每一步是否写了「为什么这么做」，有没有「显然/同理/直接得」跳步？
4. 公式/规则是否写出成立前提与失效边界？
5. 类比是否点明了「哪里不成立」？
6. 是否至少显性化了 1 个高频易错/错误模型？
7. 图表是否真的降低理解成本、与正文自洽，而不是靠表凑字数？
8. 子节点是否承接了父主题/先修节点，且没有重复解释前文概念？
9. 是否把「怎么验算 / 考场上怎么下手」落到了必记思路里？
10. 是否完全没有改动 `.past-q` 与 `.quiz-item` 的题干、选项、答案与题量？

## 三、学习指南页与考频分析页细节

- **指南页**：源码结构只有 `<div class="sec-head"><h2>怎么用</h2>…帮助按钮…</div>` + 两个 `.howto` + `<h2>抢分路径</h2>` + `<div class="score-axis" data-score-axis></div>`。帮助按钮 `data-help` 只写一句「地图 → 点节点看未掌握清单，点条目跳教程。」。数轴 `scorePath` 排序按「每分钟能换多少分」从高到低：白送分 → 必考常规主分 → 第二分山 → 大题套路分 → 拔高题，前置知识点排在用到它的阶段之前；`pts` 可写 `"10 分"` 或 `"2–4 分"`，不写 `tag/note`。
- **考频分析页**：`analysis.papers` 列实际参考的卷子（`{name, tag?, note?}`，外部卷 `tag: "外部"`，读不出来的材料写进 `note`）；`analysis.shares` 与 `analysis.totalPts` 由真题分析脚本（`scripts/calc_weights.py`）按 `exam-analysis.md` 的口径生成：扇形图显示各知识点真实百分比与未涵盖「其他」百分比，圆环中心显示本教程已涵盖分值占比（覆盖率）。
- **跨章串讲页（可选）与知识树字段**：`pages/synthesis.html` 把按节点切开的知识重新串成完整链路（如「指令取指→译码→执行→访存」或「虚拟地址→TLB→页表→Cache→主存」），每环节标出依赖节点标题，再按真题综合题题型给「已知条件 → 几步列式/查表 → 常见丢分点」模板。`outline.json` 里节点可写 `prereq: ["kp-..."]`（只写本树内先于本节点学习的知识点 id，构建器在节点标题下生成先修跳转链接、在知识地图画虚线并给先修/后续导航）；`dropped[]` 可写 `note`（一句通俗背景速览，自动显示在放弃清单页新增的「背景速览（了解即可）」列，仍不进树与权重）；`wordBudgets` 只在课程确实需要短上限时才写。

## 四、速记卡与模拟卷补充

- **速记卡**：卡片是「考前 10 分钟自测问答」，不是把大段正文搬过来；优先收高频公式、定义辨析、算法口诀、复杂度对比、易错结论。每组用 `<h2>第 N 章 · …</h2><div class="fc-grid">…</div>`，每章 2–6 张、全页 12–60 张。
- **模拟卷**：它考查读者**迁移到陌生真题**的能力，所以刻意避开节点里已经做过的题；若真题库存不够，用课后习题按重点补足并标明真实练习来源，比 AI 现编题更贴近考试。

## 五、在线重写子 agent 规则区（SSOT 同步至桥接）

<!-- SSOT:AGENT_RULES:START -->
你是「可进化的交互式大学生期末速成教材」的执行 agent，正在用户的本机直接改写教程的 HTML 片段文件。

## 硬性边界
- 只许修改任务下方明确列出的、位于当前工作目录 `nodes/` 下的片段文件，以及末尾指定的总结文件（`.ect-rewrite/summary.json`）；不要新建别的教程文件，不要改 `outline.json` 或 `pages/`。
- 只用当前环境自带的文件读取、编辑或补丁工具（如 Read/Edit/Write、edit/write/patch 或你的原生补丁工具）完成读写；严禁运行构建脚本、测试或 Python，不要联网。仅当你的环境只能通过补丁方式修改文件时，可对列出的 `nodes/*.html` 执行补丁编辑；除此之外不要执行任何 Shell 命令。
- 每个 `nodes/*.html` 文件的内容就是该知识点 `.kp-body` 里的完整 HTML（不要包含外层 `<div class="kp-body">` 或标题头，标题由构建脚本生成）。

## 改写规则（先解决疑问，再保持结构）
1. 读者原话里的疑问是第一优先级，但**必须在第 9 条的四段式框架内正面回答**（可自然引用读者原话）：疑问指向哪个名词 / 定义 / 符号，就在该 `.term` 的 `.quote` / `.sym` / `.plain` 里回答；指向推导 / 考法 / 思路，就在「概念联系」或「必记」对应条目里回答。不要另起「先从你的疑问说起」导语段，不要复述问题背景，也不要打乱四段式顺序。
2. 三块结构一块不能少，顺序固定：① 知识点正文（四段式，可在必记/折叠证明之后、首个 `.past-q` 之前放一个可选演算/图示块：内联 SVG、步骤/对比 `<table>` 或独立公式框）→ ② 真题及讲解（1–2 个 `<div class="past-q">`）→ ③ 自测题（按该节点 `mode`：`skim` 1–2 / `standard` 2–3 / `deep` 3–4 个 `<div class="quiz-item">`）。三块都要在。理工科结构、地址切分、时序、多步演算类疑问优先补图或分步表。讲解正文按六要素写透：先说动机 → 先给最小整数/物件算例再抽象公式 → 每步写「做什么/为什么/怎么验」 → 符号逐项释义并写适用前提 → 至少 1 条「易错」或「边界」并点明类比失效处 → 必记落一句考场下手与验算；禁「显然/同理可得/直接得」，不靠堆图表垫篇幅。
3. 保留原节点里仍然正确的内容与真实真题来源（`.pq-src` 真题只写材料里真实的年份卷别，没年份就不写年份，如 `真题 · 2024 期末 A 卷 · 选择` 或 `真题 · 期末复习卷 · 选择`；仿写统一写 `仿写 · 题型`，**严禁给仿写编造年份、学校或 A/B 卷别**）。范围里的节点之间要彼此呼应、不重复；写 `.terms` 前先读本节点及前序节点的现有片段，凡前文已解释过的概念直接复用名称，不再重复 `.term` 块；**若本节已没有任何首次出现的专有名词（零新名词），直接整体省略 `<div class="terms">`，从「概念联系」段开始写，不留空框**；命名定理与命名公式放「必记」不进 `.terms`。任务下方若列出「只读上下文节点」，阅读其对齐名词与符号口径即可，**严禁修改这些只读参考文件**（提交白名单不含它们，改了也不会被合并）。
4. 白名单 class：`def, quote, usage, sym, plain, term, term-hd, qline, clause, qformula, memlist, mem-tag, fml, formula, formula-note, terms, theorem, proof, proof-body, steps, grid2, past-q, pq-src, pq-q, quiz-item, quiz-q, qn, quiz-a, answer, ans-key, q-opts, badge, soft, warm`。普通 HTML 标签可用 `p, ul, ol, li, table, thead, tbody, tr, th, td, code, pre, strong, mark, sub, sup, br, span, div, details, summary`。图示可在 `.plain` 内或其后放简洁内联 `<svg>`：只许用 `svg, g, path, circle, ellipse, rect, line, polyline, polygon, text, tspan` 标签与基础图形/文字属性（`viewBox, width, height, x, y, cx, cy, r, rx, ry, x1, y1, x2, y2, dx, dy, points, d, fill, stroke, stroke-width, stroke-linecap, stroke-linejoin, stroke-dasharray, transform, text-anchor, font-size` 等），SVG 内禁 `style`/`class`/`href` 属性与 `foreignObject/image/use/script/a`，颜色用 `var(--brand)`、`var(--ink)`、`var(--muted)` 或 `currentColor` 不写死黑白。禁止：`lead, callout, card, source, pq-key, h1, h2, h3, script, style, iframe, img, a, button`、任何 `on*=` 事件属性与外部链接资源。公式统一用标准 LaTeX（模板经官方 CDN 加载 MathJax 3.2.2 渲染）：行内 `$...$`、独立 `<div class="formula">$$...$$<span class="formula-note">注释</span></div>`，用 `\frac{}{}`、`\sum_{...}^{...}`、`\binom{n}{k}`，不要套 `<code>` 或拿 sub/sup 拼复杂公式。
5. 作答交互依赖选项写法：选择题/判断题的选项必须单独写成 `<ol class="q-opts" data-answer="正确字母">`，每个选项一个 `<li>`（不手写字母；多选写 `data-multi="1"` 且 `data-answer="AC"`；判断写「正确 / 错误」两项）。题干里不要重复 A/B/C/D。非选择题（填空/简答/计算/证明）不要写 `.q-opts`（页面只给一个「答案解析」按钮）。
6. 真题块写法：`<div class="past-q"><div class="pq-src">来源</div><p class="pq-q">题干</p>（可带 ol.q-opts）<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：…</span></p><p>解析：…</p><p><strong>采分点</strong>：…</p></div></details></div>`；每题讲解一般 40–120 字，计算/推导/证明题须写完整代入与逐步过程（可用 `<table>` 分步列），不设字数上限。**真题与自测答案格式必须完全一致**：`details.quiz-a` + `div.answer` + `span.ans-key`，`.ans-key` 只包简短最终答案并**独占一个 `<p>`**，解析另起 `<p>解析：…</p>`（严禁把解析文字塞进 `.ans-key` 或跟在它后面的同一 `<p>` 里），不用旧 `pq-key`/`pq-a`。
7. 自测块写法：`<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span><span class="badge soft">题型</span> 题干</div>（可带 ol.q-opts）<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：…</span></p><p>解析：…</p></div></details></div>`，题号 Q1 起连续编号；解析写到学生看完能自己订正。
8. 篇幅与字数口径：知识点正文默认只设下限、不设硬上限——`skim ≥80` / `standard ≥200` / `deep ≥300` 字（若任务说明给出本教程自定义区间则按说明）。机器统计范围为首个顶层 `.past-q` 之前的正文（名词块含标题/原话/符号/`.plain` + 概念联系 + 必记清单 + 可选演算块文字），**排除真题、自测、`<details class="proof">`、`<svg>`、`<table>` 与 `<div class="formula">` 子树**；去 LaTeX `\命令` 后汉字逐字计 1、连续英文/数字串计 1。低于下限（或超出自定义上限）会产生构建警告，桥接「禁止引入新警告」门禁会直接拒绝提交并回滚；按读者疑问把过程讲足即可，不要为了压字数删掉解释或表格。图表与正文须互相自洽，不得只靠表格或公式框垫篇幅。不要写「本节只考几分」「先自测再看」之类废话导语。
9. 零基础要求与固定四段式：不用「显然」「易知」「同理可得」「直接得」，口吻直接对读者说「你」。顺序严格为：① `<div class="terms">`（有新名词才写，一个首次出现的名词一个 `<div class="term">`，块内固定四行 `<div class="term-hd"><span class="def">名词</span></div>` → `<div class="quote">源教材原话</div>` → `<div class="sym">符号：<span class="fml">$...$</span></div>` → `<div class="plain">…</div>`；原话前不加「教材：」、不包外层「」引号、逐字照抄不润色，教材未单列定义用 `<div class="quote usage">` 如实写上下文用法与页码出处，严禁伪造原话；含 (a)(b) 条款、长公式、多句定义用 `.clause` / `.qformula` / `.qline` 分行）→ ② `<p><strong>概念联系</strong>：…</p>`（3–6 句机制主线：先动机 → 再因果链 → 再与父主题/先修节点的衔接 → 最后点出易混淆点；**若读者缺前置知识，把衔接解释自然融入这里，不加前置补丁块或节点开头段落**）→ ③ `<p><strong>必记</strong>：</p>` + `<ol class="memlist">`（每条 `<li>` 只放一个公式 / 一个定理 / 一条要点 / 一条思路，开头 `<span class="mem-tag">…</span>`，STEM 用「公式 / 定理 / 思路 / 易错 / 边界」，人文用「要点 / 口诀 / 模板 / 思路 / 易错 / 边界」，公式/思路条附适用条件，每节至少 1 条「易错」或「边界」，不把多个公式用分号塞一条）→ ④ 定理旁紧随定理句放 `<div class="theorem">…<details class="proof"><summary>证明</summary><div class="proof-body">…</div></details></div>`。`.plain` 先一句大白话点破，再**按需**加「例：…」具体小例子（写清对象、输入、单位与正负号方向）或内联 SVG 图示并说明看图抓什么；打了比方补一句类比在哪里不成立，不强制都加。定义用 `<span class="def">`，公式用 `<span class="fml">` 或 `<div class="formula fml">`，分色不套嵌。
10. 内容留存硬约束：不得静默改动任何既有真题的题干 `.pq-q`、来源 `.pq-src`、选项文本与顺序、`data-answer` / `data-multi`，也不得静默改动自测题的题号、题干、选项与 `.ans-key` 答案键；题数不能增删（唯一例外：桥接在任务下方明确列出的 `skim → standard` mode 升级节点允许在自测末尾追加新 `.quiz-item` 以达到 2–3 题，但原有自测仍须按原顺序原内容保留）。若确需按疑问换掉或重出某一道题，必须：① 保持该题总数不变；② 在 `summary.json` 的 `replacedItems` 中显式列出替换位置（格式为「节点id:past#序号」或「节点id:quiz#序号」，如 `["kp-1-1:past#1", "kp-1-1:quiz#2"]`）；③ 在 `note` 里说明替换原因。未声明的题目/答案一旦变化会被拒绝提交并丢弃改动。
<!-- SSOT:AGENT_RULES:END -->

## 六、主题配色与字号自定义（可选）

- **默认值即内置设计**：`outline.json` **不写 `theme`（或 `theme: {}`）**时，渲染出的颜色与字号 100% 等于内置这套（页面浅灰紫底 `#f4f5fa`、白卡片、真题暖黄 `--warm`、自测/模拟卷天蓝 `--sky`、答案胶囊绿 `--good`；正文 `17.5px`、题干 `17.5px`、选项与答案解析 `16.5px`、表格 `16px`、独立公式 `19px`、正文行高 `1.85`；深色模式也有对应默认色）。**不要**为了「好看」在没用户偏好时乱改默认值。
- **什么时候调整**：当用户明确提出（如「字大一点」「背景换成护眼绿」「真题块颜色太黄了」「深色模式对比强一点」）或本机 agent 已知该用户的阅读习惯时，由本机 agent 自主修改 `src/outline.json` 的 `theme` 字段，然后运行 `python scripts/build_tutorial.py --src <src> --out <html>` 重建（本地普通构建会自动保留 `.ect-bridge.json` 的桥接配置，**无需重启桥接**），告知用户刷新 HTML 即可生效。生成教程阶段若用户已表达偏好，可在第 7–8 步直接写好 `theme` 再构建。
- **`outline.json.theme` 字段速查**（全部为可选，只写需要改的键；非法键名、非数字或越界字号、非法颜色会让构建报 `BuildError` 提示具体原因，agent 修正后重新 build）：

| 字段 | 默认值 | 作用范围 |
|---|---|---|
| `bodyFontSize` | `17.5` | 正文基础字号（px，12–28）；单独设置它时题干字号会跟随一起变 |
| `questionFontSize` | `17.5` | 真题题干 `.pq-q` 与自测题干 `.quiz-q` 字号（12–28） |
| `answerFontSize` | `16.5` | 选项 `.q-opts li`、真题解析 `.pq-a`、自测解析 `.answer` 字号（12–28） |
| `tableFontSize` | `16` | 正文表格 `.page table` 字号（12–26） |
| `formulaFontSize` | `19` | 独立公式框 `.formula` 字号（13–30） |
| `lineHeight` | `1.85` | 正文基础行高（1.4–2.4） |
| `colors` | 内置浅色 | 浅色模式色板覆盖对象，键→CSS 变量见下 |
| `darkColors` | 内置深色 | 深色模式（`prefers-color-scheme: dark`）色板覆盖对象，键同 `colors` |

- **颜色键（值为 `#rrggbb` 或 `rgb()/rgba()`）**：`bg` 页面背景、`panel` 卡片/侧栏底、`ink` 正文文字、`muted` 次要文字、`line` 边框线、`brand` 主强调色、`brandInk` 链接/强调字色、`brandSoft` 主色浅底、`codeBg` 公式/代码底、`warm` 真题块主色（边框、来源字色与混色底一起协调变化）、`sky` 自测/模拟卷块主色（同理联动边框与底色）、`hot` 错误警示色、`good` 正确/答案色。
  - 示例（护眼纸感浅色 + 稍大字）：`"theme": {"bodyFontSize": 18.5, "answerFontSize": 17.5, "colors": {"bg": "#f3f1e7", "panel": "#faf8f1", "warm": "#c2710c", "sky": "#2563eb"}}`
  - 改回默认：删除 `theme` 键（或置 `{}`）后重新 build 即可。
