# 可进化的交互式大学生期末速成教材

[![CI](https://github.com/shenbianshiyuan/exam-cram-tutor/actions/workflows/ci.yml/badge.svg)](https://github.com/shenbianshiyuan/exam-cram-tutor/actions/workflows/ci.yml)

**exam-cram-tutor** · 一本会跟着你的疑问越改越准的期末速成教程

> 把教材、课件和往年真题做成一本**单文件、离线可开、可交互**的期末速成 HTML 教程：按真题考频定重点 → 按知识依赖建知识树 → 逐节点写「知识点 → 真题讲解 → 自测题」→ 读到卡点当场提问，点「更新教材」就按你的疑问重写这一节和下面两代。

一个通用 [Agent Skill](https://agentskills.io)（`SKILL.md` + `references/` + `scripts/` + `assets/`），不绑定特定平台：WorkBuddy / CodeBuddy、Claude Code、Codex、Gemini CLI、Kimi CLI、OpenCode、Cursor 以及其他能「读指令文件 + 读写本地文件 + 跑 Python 3（3.8+，纯标准库）」的 agent 都能装。正文构建与自测判分在本地运行，不需要模型 API key；生成的单文件 HTML 双击即可打开，公式首次渲染通过官方 CDN（MathJax 3.2.2 固定版本 + SRI 校验）联网加载，离线时正文、自测与解析仍可正常查看。在线「更新教材」会调用你本机已登录的 agent CLI，并在改写前先向你确认范围、保留你的沙箱与审批设置。

## 一句话开始使用（直接用本目录里的文件）

本包已包含完整可运行的 Skill 文件（`SKILL.md`、`scripts/`、`references/`、`assets/`），无需从外部仓库克隆或下载其他安装包。直接把本包所在的本地文件夹路径交给你的 agent，或复制下面这段话发给当前 agent 即可：

```text
请阅读这个本地文件夹里的 SKILL.md，按其中的工作流帮我做期末速成教程（直接使用本目录内的文件和 scripts/ 脚本，不要从外部仓库克隆或下载其他副本）：<填写本文件夹的本地路径>
1. 先确认 Python 3.8+ 可用，然后按 SKILL.md 的材料盘点、学情确认、知识树确认流程带我完成。
2. 本机的后台常驻桥接进程（scripts/tutor_bridge.py）必须先向我说明作用、征得我的明确同意后才启动；任何 --context-file 写入前也要先用 --dry-run 预览并征得我同意。未开启桥接时直接在对话里按我的疑问改写。
```

## 为什么是「可进化」的

普通 AI 生成的复习资料是一次性的：讲得不透、例子不对，只能整本重来。这本教程**带着 `src/` 源码**，你每提一个疑问，它就当场进化一次：

- **读不懂 → 当场进化**：读到卡住的地方，点标题旁「我有疑问」或右下角「✎ 提问」记进疑问本；在疑问本点「更新教材」，它按你的原话重写这一节，并连带下面两代（子、孙）一起改，在四段式框架内正面解决你卡住的点（不另起疑问导语段）。
- **版本可追溯**：每次实际改写节点版本号 +1，标题下出现绿色横幅「已按你的疑问重讲 · 维度 · 第 N 版：改了什么」；`revisions.json` 记下维度与说明。在线桥接先在系统临时目录的**隔离副本**里让 agent 改写，验收后才合并回实时 `src/`（保留任务期间的并发外部修改，冲突时中止而不覆盖）；离线手动重写时旧片段另存 `src/.history/` 备份。
- **改完还在**：在生成教材的本机上运行桥接，点「更新教材」由**本机 agent** 改写 `src/nodes/*.html`、记入 `revisions.json` 并自动重建 HTML——刷新、打印、以后再分享都是新版。
- **疑问状态不虚报、速览随问加深**：只有本机 agent 在 `summary.json` 的 `resolvedIds` 中明确声明已解决的疑问才标为「已重讲」，没答到的继续保留在疑问本待重讲；被问且实际改写的 `skim` 速览节点由桥接把 `outline.json` 的 `mode` 升级为 `standard` 并同步满足自测题量。在线更新不改放弃清单与学情档案正文；离线对话重写可按需记录到 `analysis/learner-profile.md` 与 `analysis/changelog.md`。
- **一类问题一起改**：九种疑问维度（符号记号 / 定义术语 / 前置知识 / 推导过程 / 例子类比 / 考法题型 / 记忆口诀 / 答题模板 / 综合理解），同一棵子树里的同类毛病一次改完。
- **不是推倒重来**：保留已经讲对的内容，只改与疑问相关的表述，篇幅不许膨胀；三块结构（知识点 → 真题讲解 → 自测）始终在、知识点四段式顺序不乱（零新名词时允许省略名词块），原有真题/自测题干、选项、答案键受内容留存校验保护，答案不编造。

## 它能做什么

- **真题导向**：拆题 → 用脚本 `calc_weights.py` 算权重（`W = 0.6S + 0.4F`；外部卷分值 ×0.6 只折算分值占比 S、频次 F 不打折）→ 五星重要度；没传真题会**自动联网检索**公开卷（近 3 年 2–4 套），搜不到就如实降级并标注。
- **先定学情再动笔（两道闸门分开把关）**：第 4 步最多 3 问——① 目标分（及格 / 中上 / 冲高分）② 知识背景 / 先修基础 ③ 时间与范围，**必须先问并拿到回答**（只有本次明确说「不用问学情 / 按默认学情」才免提问，用 `standard` 为主 + `mid` 默认，**第 6 步仍确认**；说「重做一版 / 从零生成」不算免问）。第 6 步把「知识树 + 五星 + 放弃清单 + 抢分路径」给你确认后才写正文，只有你明确说「直接生成 / 不用确认 / 直接出成品」才跳过确认。`mode`（速览 / 标准 / 加强）按基础定，及格只砍难点与拔高子段；侧栏「放弃清单」页**固定生成**，统一收 0 级了解与战略放弃点（不进正文、速记卡和模拟卷；可加 `note` 在放弃清单页附一句背景速览）。
- **三块式节点 + 四段式 + 可选演算块**：每个知识点写「知识点 → 真题及讲解（暖黄）→ 自测题（天蓝）」，四段式后可配内联 SVG 图、步骤/对比表与独立公式框（图表不计入正文字数）；正文按「动机 → 直觉与具体数字 → 机制逐步（带理由）→ 形式化与适用前提 → 边界/类比失效处/易错 → 考场落点与自检」六要素讲透，默认只设下限（`skim ≥80 / standard ≥200 / deep ≥300`）不设硬上限，计算/推导题写足完整步骤；讲解段出现「显然 / 易知 / 同理可得 / 直接得」跳步词会告警，公式内控制字符直接 `BuildError` 拦截。知识树按「章 → 主题父节点 → 细分考点子节点」分层，支持节点 `prereq` 先修链接与地图虚线，多章强关联课可选跨章串讲页 `pages/synthesis.html`。知识点段按四段式：① 本节有新名词时逐块分行解释（源教材原话 → 符号定义 → 易懂解释：大白话点破后按需配一般例子或简洁内联图示；**零新名词可省略名词框**；教材未单列定义如实标注上下文用法、不伪造原话，同一概念全册只解释一次）→ ② 概念之间的联系（前置衔接融入此处）→ ③ 「必记」逐条标号换行（公式 / 定理 / 要点 / 思路 / 易错 / 边界，附适用条件，每节至少 1 条易错或边界）→ ④ 定理旁折叠「证明」按钮；定义 `.def` 靛蓝、公式 `.fml` 琥珀分色，LaTeX 由 CDN 上的 MathJax 3.2.2 矢量渲染（带 SRI 校验），长定义按 `(a)(b)` 条款与句式分行不挤在一起。
- **先作答、后看解析**：选择题点选提交自动判对错（答错只留一个「记到疑问本」按钮）；填空 / 简答 / 计算 / 算法设计只放一个「答案解析」按钮，想直接看就看。
- **读不懂就当场问，当场进化**：每个节点旁「我有疑问」、右下角「✎ 提问」；疑问本里点「更新教材」，这一节连同下面两代一起重写（并自动参考父级、兄弟与先修节点上下文以对齐术语），顶部出现「已按你的疑问重讲 · 维度 · 第 N 版」。
- **一本书都在一个 HTML 里**：侧栏知识树（滚动跟随高亮）、掌握度进度条（看完 40 + 理解 30 + 自测 30）、知识树地图、抢分路径数轴、考频分析（参考试卷 + 分值环形图）、考前速记卡、放弃清单、**每章末尾「下一章 / 下一站」跳转按钮**、打印样式、深色模式，离线双击即开。

## 快速开始

### 1. 使用 / 安装 Skill（全部基于本地包内文件）

**你手上这份本地文件就是完整可用的 Skill**，直接在支持 Skill 的 agent 里加载包含本包 `SKILL.md` 的目录即可使用（目录名建议保持为 `exam-cram-tutor`，与 frontmatter `name` 一致，第一层即 `SKILL.md`）；也可以按上面「一句话开始使用」直接把本地文件夹路径发给 agent。所有 Python 脚本直接在本包的 `scripts/` 目录下运行，不需要从外部仓库克隆或下载其他版本。

如需把这份本地文件复制安装到某个 agent 的 Skill 目录，可用包内自带的纯 Python 安装脚本（只在本机复制文件，不访问网络）：

```bash
# 1) 先预览会检测到哪些目标、写入哪些目录（完全不写盘）
python scripts/install_skill.py --targets auto --dry-run
# 2) 向用户展示预览到的目标与目录、征得明确同意后，再正式本地复制（更新已有版本加 --force，覆盖前自动备份）
python scripts/install_skill.py --targets auto
# 也可预览装进通用共享目录 ~/.agents/skills（Codex/Gemini/Kimi/OpenCode/Cursor 可读，先预览并征得同意）
python scripts/install_skill.py --targets shared-agents --dry-run
```

手动本地复制也可以：先告知用户目标路径并取得同意，再把本地包目录整体复制到对应目录（例如 `~/.workbuddy/skills/exam-cram-tutor` 或 `~/.claude/skills/exam-cram-tutor`），保证目标目录第一层就是 `SKILL.md`。

> **`--context-file` 与 `--force` 的授权规则**：任何向 `AGENTS.md` / `CLAUDE.md` 等上下文文件写入内容（`--context-file`）或覆盖已有安装（`--force`）的操作，都必须先用 `--dry-run` 把目标文件路径和将写入的文本展示给用户、取得用户明确同意后，才去掉 `--dry-run` 执行。绝不默认自动写入用户配置文件。
>
> 更多宿主目录映射（Codex、Gemini、Kimi、OpenCode、Cursor）见 [`references/cross-agent.md`](references/cross-agent.md)。

### 2. 生成第一份教程

把教材 PDF / 课件 / 往年真题（越全越好）发给 agent，说：

   > 帮我做一份《数据结构》的期末速成教程，从零学，目标及格

Agent 会做：盘点材料 → 学科分类 → 拆真题建题库、算权重与重点 → 问你 3 个问题（第一问是目标分）定裁剪与 `mode` 规则 → 整合考点 → 建树落各节点 `mode`、给你看知识树和抢分路径确认 → 写内容 → `--strict` 0 警告构建出 `数据结构-期末速成教程.html`。

构建完双击打开 HTML 开始学。读到卡住的地方点「✎ 提问」记下来，在疑问本点「更新教材」——见下面「『更新教材』与本机 agent 桥接全流程」。

## 目录结构

```
exam-cram-tutor/
├── SKILL.md                  # 入口：9 步流程、硬规则、脚本命令、何时读哪份参考
├── README.md
├── LICENSE                   # MIT（本 skill 自身代码与文档）
├── THIRD_PARTY_NOTICES.md    # MathJax（Apache-2.0，CDN 加载）第三方组件声明
├── LICENSES/Apache-2.0.txt   # 随包分发的 Apache-2.0 许可证原文
├── .github/workflows/ci.yml  # GitHub Actions：Windows / Ubuntu / macOS × Python 3.12/3.13 + Ubuntu 22.04 Python 3.8 回归测试
├── references/
│   ├── material-intake.md    # 材料盘点、置信度、联网检索、安全围栏
│   ├── subject-type.md       # 学科分类判据 + 文 / 理两套写法
│   ├── learner-assessment.md # 考点整合、3 问评估、mode、目标分裁剪、dropped
│   ├── exam-analysis.md      # 拆题、权重、定级、outline.json 字段、考频分析页
│   ├── writing-guide.md      # 唯一手写规则母本（SSOT）：三块节点、四段式、字数预算、指南页、速记卡、模拟卷
│   ├── html-components.md    # 片段规则与全部可用组件代码样例（含文末废弃组件黑名单）
│   ├── question-loop.md      # 提问 → 近层子树重写操作手册
│   └── cross-agent.md        # 跨 Agent 安装位置、CLI 参数矩阵、登录预检、自定义适配与离线兜底
├── scripts/
│   ├── init_tutorial.py      # 初始化 src 骨架
│   ├── build_tutorial.py     # 拼装单文件 HTML（分层校验门禁）
│   ├── calc_weights.py       # 真题权重统一计算（外部卷 S 分子分母 ×0.6、F 不折算）与 analysis 写回
│   ├── sync_rules.py         # 把 writing-guide.md 规则区块同步到 SKILL.md 与桥接 prompt（--check 自检）
│   ├── agent_profiles.py     # 跨 agent profile 配置表（CLI 参数、登录、宿主识别、Skill 目录 + 外部 JSON 合并）
│   ├── install_skill.py      # 把本 skill 安装到多家 agent 的 Skill 目录 / 写引导块（覆盖前备份、幂等）
│   ├── tutor_bridge.py       # 本机 127.0.0.1 桥接：页面「更新教材」经确认后交给本机 agent CLI 改 src 并重建（含 --preflight 预检）
│   └── subtree.py            # 查知识树 / 输出某节点的重写范围
├── assets/
│   └── template.html         # HTML 外壳与交互（公式通过带 SRI 哈希的官方 CDN 标签加载 MathJax 3.2.2，不打包压缩 JS）
├── tests/
│   ├── test_safety.py        # 安全网回归测试（留存校验、结构门禁、桥接回滚/超时/越权还原、登录分流）
│   ├── test_spec_rules.py    # 口径裁决回归测试（权重折算、字数口径、SSOT 同步、硬错误退出码、外围页面规范）
│   ├── test_v13_rules.py     # v1.3 规则回归测试（字数区间、wordBudgets、串讲页、prereq、dropped.note、平铺树与 context）
│   ├── test_v14_explanation.py # 讲解六要素测试（公式控制字符硬拦截、讲解跳步词边界、SSOT 与留存回归）
│   ├── test_v15_bridge_consent.py # 桥接同意门禁测试（本机未开启/分享件区分、未确认范围拒跑、范围确认弹窗）
│   └── test_cross_agent.py   # 跨 agent 回归测试（7 类 CLI 参数/登录/探针、模拟子进程端到端改写、stdin、安装脚本）
└── examples/                 # 示例源码（数据结构，2 章 8 节点，--strict 0 构建警告）
```

> 注：上面是源码仓库完整目录结构；打包分发的标准 ZIP 包含运行所需的 `SKILL.md`、`README.md`、`scripts/`、`references/`、`assets/` 与许可证文件，`tests/`、`examples/`、`.github/` 仅在源码仓库中提供，不影响正常使用。

## 构建门禁与回归测试

- **分层门禁**：安全/结构错误（`<script>`/事件属性/未闭合标签/缺 `details.quiz-a` 与 `.ans-key` 答案块/`data-answer` 缺失或越界/节点白名单外标签或 class/不安全 SVG）在**普通构建也会抛 `BuildError`、以退出码 `1` 失败且不写出坏 HTML**。教学规范问题（四段式顺序、`.term` 内序、字数下限 `skim ≥80 / standard ≥200 / deep ≥300`（默认不设上限，可用 `outline.wordBudgets` 自定义区间）与知识树扁平度、速记卡每章 2–6 张且总量 12–60 张、模拟卷题干查重、指南页两个 `.howto` 且无表格、多选漏 `data-multi` 等）给警告：普通构建退出码 `0`，加 `--strict` 则以退出码 `2` 失败；正式交付必须 `--strict` 达到退出码 `0` 且 `no warnings`。
- **桥接增量门禁**：在线重写若**新增任何警告**、触发构建 `BuildError`、或改动既有真题/自测的题干、选项、答案键（含真题答案），会**自动回滚**并保留原文件与 HTML；并发外部修改通过隔离暂存目录 + 三方合并保留。修改规则只改母本 `references/writing-guide.md`，再运行 `python scripts/sync_rules.py`（自检加 `--check`）。
- 修改 `scripts/` 或 `assets/template.html` 后，请运行回归测试（纯标准库 `unittest`，全部在临时目录执行，不碰你的教程）：

  ```bash
  python -m unittest discover -s tests -v
  ```


## 「更新教材」与本机 agent 桥接全流程

浏览器页面本身**不调模型、不存 API key**。能否在 HTML 里直接点「更新教材」改写源文件，取决于本机桥接服务（`scripts/tutor_bridge.py`）是否在运行、以及桥接调起的本机 agent 命令行是否已登录授权。

### 1. 桥接是怎么工作的（一条链路）

```
HTML 疑问本「更新教材」
  → 先弹出「确认本次改写范围」清单（被问节点 + 向下 rewriteDepth 代的具体标题与节数），读者点「确认改写」才继续；点「取消」不发请求
  → 带着随机 token（X-Bridge-Token）与 confirmed:true、scopeIds 请求本机 127.0.0.1 的 POST /rewrite
  → 桥接按疑问的知识点取「该节点 + 向下 rewriteDepth（默认 2）代」，写完整 prompt 到 src/.ect-rewrite/prompt.md（并复制到临时副本）
  → 拉起本机 agent CLI（默认超时 600s），cwd 为系统临时目录的隔离副本；agent 只在副本里改允许范围内 nodes/*.html 并写 .ect-rewrite/summary.json（含 resolvedIds）
  → 桥接验收副本：片段安全/结构、内容留存（真题与自测答案键都保护；换题须 replacedItems 声明；mode 升级节点允许末尾追加自测）、增量构建警告
  → 验收通过后才提交到实时 src/：只三方合并「允许范围内且实际改过」的节点（保留并发外部修改，重叠冲突中止不覆盖），忽略副本里的范围外/非节点改动；由桥接把改写的 skim 被问节点 mode 升为 standard，按 resolvedIds 标记已解决疑问，写入 revisions.json 并重建 HTML（继续带 bridge 配置）
  → 页面每 2 秒轮询 /job，成功后自动刷新，顶部出现绿色横幅「已按你的疑问重讲 · 第 N 版」；未列入 resolvedIds 的疑问仍显示「待重讲」
```

桥接端会强制校验 `confirmed` 与 `scopeIds`：未确认返回 `scope_confirm_required`、范围不一致返回 `scope_changed`，都不会调起子进程。未开启过桥接的本机普通 HTML 会带 `shareOnly:false` 与本地启动命令：读者第一次点「更新教材」会弹出「本机在线更新尚未开启」引导（可复制终端启动命令，或回对话让 agent 开启），不会被误报成「分享状态」。只有加 `--no-bridge` 才产出不带桥接的干净分享副本（带 `shareOnly:true`，点击更新弹分享说明与一键复制疑问清单）。

桥接启动时会把 `url` / `token` / `startCmd` / `agentLabel` / `loginCmd` 写进 `<src>/.ect-bridge.json`。之后在本机普通运行 `build_tutorial.py` 会**自动保留桥接配置**，不会把本机教程冲成未开启状态。`.ect-bridge.json`、`.ect-rewrite/`（含登录凭据与日志）都已在 `.gitignore` 里排除。

### 2. 网页在线更新的开启方式：先征得你同意，再启动桥接

当你在自己电脑上用 agent 生成教程时，是否开启网页里的在线「更新教材」（本地桥接）**由你决定，agent 不会不问自启**：

1. **agent 先问你一次**：交付前 agent 会用 `AskUserQuestion` 等结构化提问工具主动询问（不会默默跳过）。开启后会在本机启动一个常驻小服务（`scripts/tutor_bridge.py`，只监听 `127.0.0.1` 本机回环地址），之后你在网页里点「更新教材」并确认改写范围时，它会调用你本机的 agent CLI 在隔离副本中改写指定小节并自动重建网页。你可以直接回答「开启」或「不用开」（这一问也可并入第 6 步知识树确认一起问）。
2. **你同意后，agent 照常一键配好**：只有你明确同意后，agent 才运行预检 `tutor_bridge.py ... --preflight --probe-auth`（在系统临时目录做最小授权测试，不改教程文件），并用宿主的后台任务机制（如 `run_in_background`）启动常驻桥接；桥接启动时会自动把 HTML 重建为带 `__ECT_BRIDGE__` 配置的版本并交给你。之后你在网页里点「更新教材」即可一键进化，无需重复启动。
3. **若你当时不想开**：agent 照常交付完整 HTML，并把启动命令 `startCmd` 给你备用；以后你随时在自己终端运行它（或在对话里让 agent 征得你同意后启动），桥接启动时会自动把网页升级成可在线更新的版本。不想单独登录 CLI 的用户（如 WorkBuddy 桌面端、Kimi 用户）也可以直接在对话里按疑问让 agent 改写，每次改文件都由宿主原生权限弹窗征得你同意后执行。
4. **登录与权限都在明面上处理**：若开启桥接时预检报 `auth_required`，agent 会把 `loginCmd` 给你，请你在自己的系统终端里运行并交互登录（桥接不代替你写凭据文件）。桥接调起的子 CLI 不带任何自动批准参数，完整继承你的沙箱与审批环境设置。

### 3. 新用户手动接桥接（自己启动 / 重启桥接的步骤）

如果你手里只有源码目录，或者重启电脑后桥接停了，在自己电脑上按这 4 步手动接上：

```bash
# 第 1 步：确保本机 agent CLI 已登录（没用过就先在终端登录一次）
#   Claude Code：claude（进入后按引导或 /login）   Codex：codex login
#   Gemini CLI：gemini（首次授权或 /auth）         Kimi：  kimi login（网页设备码授权）
#   OpenCode：  opencode auth login               Cursor：cursor-agent login
#   独立 CodeBuddy：codebuddy 进入后输入 /login

# 第 2 步：启动桥接（它会自动重建 HTML 并注入 bridge 配置；保持终端窗口开着，Ctrl+C 停止）
python scripts/tutor_bridge.py --src <src目录> --out <课程>-期末速成教程.html --port 8765 --agent kimi
# --agent 内置可选 codebuddy | claude | codex | gemini | kimi | opencode | cursor（含别名；--list-agents 查看全部 profile 与可用状态）
# 不填时按 宿主会话标记 → PATH 顺序 自动探测；自定义命令可用 --agent-cmd "<命令>"（支持 {prompt_file}/{prompt}/{full_prompt}/{stdin}）
# 或在 --agent-profiles <json>（默认也读 ~/.exam-cram-tutor/agents.json 或 ECT_AGENT_PROFILES）里自定义/覆盖 profile
```

3. 如果终端提示未找到 agent CLI，用 `--list-agents` 看缺哪个命令，改用 `--agent <已装的>` 或 `--agent-cmd` 重启。
4. 用浏览器打开桥接重建出的那份 HTML，开始记疑问、点「更新教材」。端口 `8765` 被占时桥接会自动往后挑空闲端口，并同步把新地址和新 token 写进 HTML。

### 4. 各状态下点「更新教材」的表现

权限弹窗 `#permModal` 的层级（`z-index:260`）高于疑问本抽屉（`130`）与遮罩（`125`），在疑问本内点更新时弹窗一定显示在最上层：

| 当前状态 | 点「更新教材」会发生什么 |
|---|---|
| 桥接在线、授权齐全 | 在临时隔离副本调本机 agent CLI 改写 → 校验后合并允许范围内的改动节点回实时 `src/` → 按 `resolvedIds` 勾已解决疑问、升级改写的 `skim` 被问节点 → 更新 `revisions.json` 并重建 HTML → 页面自动刷新出绿色横幅。 |
| 桥接没启动 / 连不上 | 弹窗给 `startCmd` 终端启动命令（一键复制）+「我已启动/已授权，继续更新」；若浏览器提示「本地网络访问」权限请允许。若桥接重启换了 token（403），页面会自动刷新加载新 token。 |
| `auth_required`（未登录 / 401） | 弹窗给一键复制的 `loginCmd` 和登录步骤：请用户在自己的系统终端里运行该命令进入交互界面完成登录（如 `codebuddy`、`claude` 等进入后按提示或输入 `/login`）。完成后点「我已完成登录，重试更新」。 |
| `permission_denied` / `agent_missing` / 超时 | 对应弹窗列出需授权的权限项或重启参数建议、日志路径 `src/.ect-rewrite/agent.log`，并带重试按钮。 |
| 纯分享状态（`--no-bridge` 构建，或别人分享给你的单个 HTML 连不上原电脑桥接） | HTML 无 `__ECT_BRIDGE__` 时不弹窗，只在疑问本状态行提示「当前是分享状态：未接入本机 agent，无法更新教材」。 |

**跨 agent 与安全性**：内置 7 个 CLI 家族 profile（`codebuddy`（含 `cbc` 与 WorkBuddy 内置版）、`claude`、`codex`、`gemini`、`kimi`、`opencode`、`cursor`），全部支持生成时 `--preflight --probe-auth` 登录探测，登录命令按各家官方方式生成（如 `kimi login`、`opencode auth login`、`cursor-agent login`）。桥接会把解析到的 `--agent` 固定写进 `startCmd`；子进程在系统临时目录隔离副本运行，子 agent prompt **不绑死工具名**（允许用各家原生的文件编辑或补丁工具，只禁跑构建/测试/Python 与联网），实际安全由「只允许合并任务范围内 `nodes/*.html` + 结构/内容留存/增量警告门禁 + 失败回滚」保证。内置 CLI 参数已按官方文档核对并用模拟子进程做端到端测试，**不代表已在本机真实账号下逐一联网实测**；完整参数表、外部 JSON 自定义写法见 `references/cross-agent.md`。

### 兼容性矩阵与实测状态（如实说明）

| 能力 | WorkBuddy / CodeBuddy | Claude Code / Codex | Gemini / Kimi / OpenCode / Cursor |
|---|---|---|---|
| 在宿主内按 `SKILL.md` 生成与离线改教程 | 已实测可用（frontmatter 合规校验 + 流程门禁） | 通用 Agent Skills 规范（`SKILL.md` + Python 标准库） | 通用规范 + 各自 Skill 目录（可用 `install_skill.py` 安装） |
| HTML 内点「更新教材」走本机 CLI 桥接 | 已实测 | CLI 参数按官方文档核对 + 模拟子进程端到端测试；**真实账号联网首验建议先跑下方预检** | 同左（参数依据与特殊限制见 `cross-agent.md` §三） |

在任何装有目标 CLI 的电脑上，你可以先用一条命令做真实预检（会在系统临时目录做一次最小只读调用验证登录态，不修改教程文件；若未登录会返回 `probeStatus: "auth_required"` 与对应 `loginCmd`）：

```bash
python scripts/tutor_bridge.py --src <src目录> --out <html路径> --agent claude --preflight --probe-auth
```

### 把 Skill 本身安装到其他 Agent（宿主内直接用）

在支持 Skill 的宿主里，不依赖桥接也能生成教程、并在对话里按疑问改教材（离线兜底在**任何**能读写文件、跑 Python 的 agent 里都能用）。用自带脚本安装：

```bash
python scripts/install_skill.py --list                          # 看各家 Skill 目录（只读）
python scripts/install_skill.py --targets auto --dry-run        # 先预览要复制到哪些目录（不写盘）
# 以下三条会把文件复制到本机 Skill 目录，请向用户展示预览目标并取得同意后执行：
python scripts/install_skill.py --targets auto                  # 复制到自动检测到的本机 agent 目录
python scripts/install_skill.py --targets claude,codex,gemini,kimi,opencode,cursor --force --dry-run  # 先预览覆盖更新
python scripts/install_skill.py --targets shared-agents         # 本地复制进通用 ~/.agents/skills（先经用户同意）
# --context-file 会修改 AGENTS.md / CLAUDE.md 等文件：仅在用户明确同意后使用，且先 --dry-run 预览：
python scripts/install_skill.py --targets codex --scope project --project-dir . --context-file ./AGENTS.md --dry-run
```
内容完全一致的重复安装会自动跳过（幂等）；内容有差异时不加 `--force` 不覆盖（跳过并返回非零退出码），加 `--force` 会先备份再替换（覆盖前先征得用户同意）。脚本自动排除缓存与本地桥接配置。注意同一家宿主别同时装进它都会扫描的两个目录（如 `~/.gemini/skills` 和 `~/.agents/skills`）。

## 配色与字号：默认这套，本机 agent 可按你的习惯调

教程的默认配色（真题暖黄、自测/模拟卷天蓝、答案胶囊绿、浅色页面底、深色模式适配）与字号（正文 `17.5px`、选项与答案 `16.5px`、表格 `16px`、公式 `19px`）就是一套开箱即用、对比度协调的默认方案；**不做任何配置时渲染结果与默认完全一致**。

想换风格时，不用自己改 CSS，直接告诉你的本机 agent 即可，例如：
> 「把正文调到 19px、答案解析 18px，背景换成护眼米色，深色模式下对比再高一点」

agent 会修改该教程 `src/outline.json` 里的 `theme` 字段（支持正文/题干/选项与答案/表格/公式各自字号与行高，以及浅色 `colors`、深色 `darkColors` 两套色板覆盖），再运行 `python scripts/build_tutorial.py --src <src> --out <html>` 重新生成 HTML——本地普通构建会自动保留桥接配置，刷新页面就生效。删掉 `theme` 字段重新构建即恢复默认。

## 示例

完整示例源码（`examples/src/`，2 章 8 个知识点）随源码仓库提供；如果你手上有按本 skill 生成的 `src/` 目录，可直接在本地现场严格构建 HTML 查看效果：

```bash
python scripts/build_tutorial.py --src <src目录> --out 课程-期末速成教程.html --strict --no-bridge
```

## 脚本速查

```bash
# 从零起一个新教程的 src 骨架
python scripts/init_tutorial.py --dir <src> --course "数据结构" --subject stem --target mid --exam-date 2027-01-08

# 构建（校验 stars / scorePath / analysis / rewriteDepth、.q-opts data-answer、标签平衡等）
python scripts/build_tutorial.py --src <src> --out <课程>-期末速成教程.html

# 经用户明确同意后，启动本机桥接以启用网页在线「更新教材」（仅监听 127.0.0.1；Ctrl+C 停止；用 --agent 指定本机 CLI）
python scripts/tutor_bridge.py --src <src> --out <课程>-期末速成教程.html --port 8765 --agent <cli>

# 桥接预检（仅在用户同意开启桥接后运行，不启动常驻服务）：输出 JSON；加 --probe-auth 做最小授权探测
python scripts/tutor_bridge.py --src <src> --out <课程>-期末速成教程.html --preflight --probe-auth

# 生成只发给别人看的干净分享副本（不含 bridge、不保留本地桥接配置）
python scripts/build_tutorial.py --src <src> --out <分享版.html> --no-bridge

# 查知识树 / 某节点的重写范围（第 0–N 代 + skipped）
python scripts/subtree.py --src <src> --kp kp-1-2 --with-html
python scripts/subtree.py --src <src> --tree
```

- 脚本只用 Python 标准库（3.8+），Windows / macOS / Linux 通用；`python` 或 `python3` 均可。
- 模板不引外部图片、外部字体或其他第三方脚本；唯一外部资源是通过带 SRI 完整性哈希的标准 `<script src>` 标签从 jsDelivr 官方 CDN（`https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js`）加载固定版本 MathJax `3.2.2`（Apache-2.0，skill 包内不打包压缩 JS）把 LaTeX 公式渲染成矢量 SVG。首次渲染公式需联网；断网时正文、自测判分与解析仍可正常离线使用，公式位置显示 LaTeX 源码并提示联网刷新。定义包 `<span class="def">`、公式包 `<span class="fml">` 分色突出，颜色随 `outline.json.theme` 联动；页面不直接联网调模型，重写由本机桥接在你确认改写范围后交给本机 agent 完成（子进程继承父会话沙箱与审批、不带自动批准参数；也可在当前宿主对话里经原生确认修改）。

## 常见问题

**没传真题能做吗？** 能。agent 会先联网找公开卷；找不到就按课件 / 作业 / 教材估权重，并在考频分析页标「低置信度 / 估计」。之后补上本校卷可以重算。

**全是扫描版 PDF / 拍照怎么办？** agent 会先探测文本层；读不出会如实告诉你，请先把关键页转成文字 / Markdown 再继续，绝不猜内容。

**要装什么依赖吗？** 不需要 Python 第三方库，只需要 Python 3.8+（纯标准库）和现代浏览器；公式渲染需要联网加载一次官方 CDN 的 MathJax 3.2.2（离线时正文和自测照常能用）。想点「更新教材」在线重写时，本机还需有可桥接的独立 agent 命令行（如已安装的 Claude Code、Codex、CodeBuddy CLI 等）并用 `tutor_bridge.py` 启动桥接；Kimi 或 WorkBuddy 桌面用户直接在各自原生会话里按疑问改写即可。

**本机生成的教程为什么提示「分享状态」？** 常见三种情况：① 生成时你还没开启在线桥接或尚未启动桥接进程——这是正常的，直接把疑问发回当前对话就能让 agent 按你的原话改；想启用网页一键更新时，让 agent 在你同意后启动桥接，或自己在终端运行 `startCmd`，桥接启动会自动把网页重建为带在线更新的版本。② HTML 是用 `--no-bridge` 生成的分享副本。③ 之前启动过的桥接进程已关闭（桥接运行期间会把连接信息记在 `src/.ect-bridge.json`，重启桥接即恢复）。

**桥接子进程会绕过我的权限审批吗？** 不会。桥接不传递任何自动批准或跳过权限确认的 CLI 参数，且子进程完整继承父会话的沙箱、审批和权限环境变量；改写前还会先确认改写范围。如果在非交互模式下子 CLI 因需要人工审批而拒绝写文件，桥接会返回 `permission_denied`，引导你回到当前宿主对话里，由宿主 agent 通过原生权限确认弹窗逐次征求你同意后修改。

**把 HTML 发给别人，对方点「更新教材」能用吗？** 单个 HTML 文件不带 `src/` 源码、也不该消耗你的模型额度。分享时建议用 `python scripts/build_tutorial.py --src <src> --out <分享版.html> --no-bridge` 生成干净副本：对方看到的是只读的「分享状态」提示，不会弹你的本机路径。若你直接把带 `src/` 的目录发给别人，对方在自己电脑上启动桥接（`python scripts/tutor_bridge.py --src <src> ...`）后就能在他自己的电脑上更新他自己的副本。

**可以打印吗？** 可以。打印时答案全部展开、按钮和侧栏隐藏，适合打出来考前过。

## 问题反馈与建议

欢迎使用和提意见！无论是 **Skill 生成流程不好用、构建报错、桥接连不上某个 CLI、参数模板需要更新**，还是功能建议，都欢迎反馈：

- **GitHub Issues（推荐，便于公开追踪与去重）**：<https://github.com/shenbianshiyuan/exam-cram-tutor/issues>（已附 Issue 模板）
- **邮件反馈**：<mailto:3076687299@qq.com>（标题建议写 `[exam-cram-tutor] 简要问题描述`）

反馈时请尽量附上以下信息，能大幅加快定位：
1. 操作系统与 Python 版本（`python --version`），以及使用的宿主 / agent CLI 类型与版本；
2. 报错时的完整命令行、终端输出或 `src/.ect-rewrite/agent.log` 末尾片段；
3. 如果与「更新教材」桥接有关，附上预检结果：
   `python scripts/tutor_bridge.py --src <src目录> --out <html路径> --preflight --probe-auth`
   （输出里的 `loginCmd` / `startCmd` 请自行确认是否需要保留本机路径后再贴出）。

> **隐私提醒**：反馈或截图时**请勿粘贴**桥接 `token`（HTML 内 `__ECT_BRIDGE__` 中的长随机串）或你的 API Key；如果日志里带有这些字段，请打码后再发。
> 注意：HTML 页面里的「✎ 提问 / 我有疑问」是给**你那本教程的知识点内容**提疑问用的，不是本开源项目的反馈入口。

## 许可证与第三方组件

- 本项目自身的代码、脚本与文档采用 [MIT License](LICENSE)。
- 公式渲染器 **MathJax 3.2.2** 采用 **Apache License 2.0**，运行时从 jsDelivr CDN 固定版本地址加载（带 SRI 校验），本仓库不捆绑其代码文件；详见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 与 [`LICENSES/Apache-2.0.txt`](LICENSES/Apache-2.0.txt)。
