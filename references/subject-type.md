# 学科分类与两套写法

流程第 2 步：**先分类，再动笔**。同一份大纲，计算型课和背诵型课的正文、真题讲解、自测配比、速记卡完全不同；分类错了，后面全歪。

产出：`src/analysis/subject-type.md` + `outline.json` 根字段 `subjectType`（`stem` / `humanities` / `mixed`）。

## 1. 判据（看真题题型分值占比，不看专业名）

| 真题里占大头 | 判定 | 说明 |
|---|---|---|
| 计算 / 证明 / 算法设计 ≥ 50% | `stem` | 理科、工科、数学、算法、物理、化学、电路… |
| 选择 / 填空 / 名词解释 / 简答 / 论述 ≥ 60% | `humanities` | 文科、法学、历史、思政、语言类（先归这里） |
| 两边都明显，或各章不同 | `mixed` | 逐章 `tilt: "calc" \| "recite"` |

- 没有真题时：看课件 / 教材里「公式 + 例题」和「概念要点 + 论述题」的比例。
- 拿不准 → `mixed`（最稳，允许逐章倾斜）。
- 语言类先归 `humanities`（词汇 / 语法 / 翻译 / 写作四块），不单列。

## 2. 输出与告知

`analysis/subject-type.md`：

```markdown
# 学科分类
- 判据：真题里计算/证明/算法设计约 62% → stem
- 结论：stem
- 依据：2024 A 卷 计算 40 分 + 算法设计 20 分 + 证明 10 分 = 70/100
- 混合型逐章 tilt：（仅 mixed 填）
```

一句话告知用户：「这门课按计算型来写（真题里计算/证明占大头）；不对的话告诉我。」之后照常往下走，不等人确认。

## 3. 两套写法约束（总表）

| 维度 | `stem`（章 `tilt: calc`） | `humanities`（章 `tilt: recite`） |
|---|---|---|
| 主线 | 题型识别 → 解题步骤 → 例题走查 → 变式 → 错因 | 考点要点 → 记忆框架 / 口诀 → 名词 / 简答模板 → 默写自测 |
| 知识点块 | 公式、条件、步骤、算法模板；**必须带数字走一遍** | 要点编号清单 + 口诀 / 框架 + 对比表 + 答题术语 |
| 真题及讲解 | 从哪下手 → 分步 → 采分点 / 写到哪步给分 | 题目问什么 → 踩点关键词 → 分点写几条 |
| 自测配比 | 计算 / 算法 / 证明 ≥ 60% | 填空 / 默写 / 名词解释 / 简答 ≥ 60% |
| 速记卡 | 公式、复杂度结论、步骤口诀 | 必背条、名词、口诀、简答骨架、时间线 |
| 重要度呈现 | 统一五星 ★（证据在星标悬停 `freq` 与 `analysis.shares`） | 同左 |

三块结构（知识点 → 真题及讲解 → 自测题）与禁用清单对两类完全相同；其中知识点段统一按**四段式**（`.terms` 有新名词才写、块内「教材原话 → 符号 → 易懂解释」，零新名词可省略 → 概念联系 → 必记标号清单 → 定理旁证明按钮）书写，定义用 `.def`、公式用 `.fml` + LaTeX 分色突出。完整硬规则以母本 `writing-guide.md` 为准，组件 HTML 样例见 `html-components.md`。

## 4. `stem`：知识点与真题怎么写

**知识点段**——先逐行解释本节首次出现的名词（零新名词可省 `.terms`），再串联系、列必记；`.plain` 用大白话点破后按需配例子或图示（`.mem-tag` 用「公式 / 定理 / 思路」）：

```html
<div class="terms">
  <div class="term">
    <div class="term-hd"><span class="def">顺序表</span></div>
    <div class="quote">……（此处逐字照抄源教材对顺序表的定义，不改写、不润色）</div>
    <div class="sym">符号：<span class="fml">$L[1..n]$</span>（<span class="fml">$n$</span> 为表长）</div>
    <div class="plain">通俗：用连续内存挨个儿放元素。</div>
  </div>
  <div class="term">
    <div class="term-hd"><span class="def">随机访问</span></div>
    <div class="quote usage">……（教材未单列定义时按上下文如实说明并标页码出处，不伪造原话）</div>
    <div class="sym">符号：<span class="fml">$O(1)$</span></div>
    <div class="plain">通俗：按下标一步直接取到元素。</div>
  </div>
</div>
<p><strong>概念联系</strong>：顺序表地址连续，所以能用首地址加下标偏移一步取元素；代价是插删必须搬动后面的元素。</p>
<p><strong>必记</strong>：</p>
<ol class="memlist">
  <li><span class="mem-tag">公式</span>随机访问 <span class="fml">$O(1)$</span>。</li>
  <li><span class="mem-tag">公式</span>第 <span class="fml">$i$</span> 个位置插入后移 <span class="fml">$n-i+1$</span> 个元素，平均 <span class="fml">$n/2$</span> 个，即 <span class="fml">$O(n)$</span>。</li>
  <li><span class="mem-tag">思路</span>看到「按下标频繁查」选顺序表，看到「频繁在中间插删」选链表。</li>
</ol>
```

**真题讲解**——写「怎么下手」而不是只写答案：

```html
<div class="past-q">
  <div class="pq-src">真题 · 2024 期末 A 卷 · 计算（示例）</div>
  <p class="pq-q">长度为 n 的顺序表，在表头插入一个元素的时间复杂度是多少？</p>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：$O(n)$</span></p><p>解析：表头插入要后移全部 $n$ 个元素，移动次数与 $n$ 成正比 → $O(n)$。</p><p><strong>采分点</strong>：写出「后移 $n$ 个」+ 结论 $O(n)$。</p></div></details>
</div>
```

要求：

- 公式 / 步骤 / 算法模板要**能照抄上考场**；推导与计算走一遍带数字的例子，不写「易得」「显然」。
- 有多个步骤的题写清采分点（写到哪一步给分）。
- 自测里至少 1 道「只改一个条件」的变式（`<span class="badge warm">变式</span>`），别全是同型原题。

## 5. `humanities`：知识点与真题怎么写

**知识点段**——同样按四段式：先解释首次出现的专有名词，再串关系、列必记（`.mem-tag` 用「要点 / 口诀 / 模板 / 思路」，可带答题模板或对比表）：

```html
<div class="terms">
  <div class="term">
    <div class="term-hd"><span class="def">两大历史任务</span></div>
    <div class="quote">……（此处逐字照抄源教材对两大历史任务的表述，不改写、不润色）</div>
    <div class="sym">符号：无（文科以术语与要点作答）</div>
    <div class="plain">通俗：先争取独立，再搞现代化建设。</div>
  </div>
</div>
<p><strong>概念联系</strong>：民族独立、人民解放是前提，国家富强、人民幸福是目标，二者先后衔接、不可颠倒。</p>
<p><strong>必记</strong>：</p>
<ol class="memlist">
  <li><span class="mem-tag">要点</span>争取民族独立、人民解放（反帝反封建）。</li>
  <li><span class="mem-tag">要点</span>实现国家富强、人民幸福（现代化建设）。</li>
  <li><span class="mem-tag">口诀</span>先独立，再富强；前者是前提，后者是目标。</li>
</ol>
```

**真题讲解**——写「踩点关键词 + 分点几条」：

```html
<div class="past-q">
  <div class="pq-src">真题 · 2024 期末 A 卷 · 简答（示例）</div>
  <p class="pq-q">简述近代中国两大历史任务及其关系。</p>
  <details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：民族独立与人民解放（前提），国家富强与人民幸福（目标）</span></p><p>解析：① 两大任务：民族独立、人民解放；国家富强、人民幸福。② 关系：前者是后者的前提，后者是前者的目的。</p><p><strong>采分点</strong>：两大任务全称写对 + 写出「前提与目的」关系。</p></div></details>
</div>
```

要求：

- 每个考点给「必背要点 + 记忆抓手（口诀 / 框架 / 对比表）+ 答题模板（分点、术语）」。
- 名词解释写「定义 + 要素 + 一句话意义」；简答 / 论述写「总—分—总」骨架和踩点词。
- 自测以默写 / 填空 / 名词解释 / 简答为主，答案写「踩点给分」的要点，读者能自己对照订正。

## 6. `mixed`：逐章倾斜

- `subjectType: "mixed"` 时，**每章**都要写 `tilt: "calc"` 或 `"recite"`（缺失构建会警告）。
- 章的标题行会自动显示徽章：`计算型` / `背诵型`。
- 按章内真题题型判 tilt：这章计算题多就 `calc`，简答论述多就 `recite`；章内两种都多就按分值更大的一边。
- 逐章 `tilt` 记进 `analysis/subject-type.md`，节点不必重复写 `tilt`（单节点特例可写）。

## 7. 自测题型配比与速记卡

| 学科 | 自测里至少 60% 是 | 速记卡优先收录 |
|---|---|---|
| stem / calc | 计算、算法设计、证明、推导、画图 | 公式、复杂度结论、步骤口诀、适用条件 |
| humanities / recite | 填空、默写、名词解释、简答、论述提纲 | 必背条、名词、口诀、简答骨架、时间线 |

自测题量按 `mode`：`skim` 1–2 道、`standard` 2–3 道、`deep` 3–4 道。

## 8. 常见错误

- 按专业名直接判：法学里的「法律逻辑」、管理里的「运筹学」可能都是 `stem`——看题型分值。
- 文科节点写满公式推导，或理科节点只列概念不写步骤。
- `mixed` 忘记给章写 `tilt`，或章内所有节点都一个写法。
- 真题讲解只写答案不给踩分点 / 不写「从哪下手」。
- 自测全是选择题，和真题题型配比不符。
