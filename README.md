# 可进化的交互式大学生期末速成教材

[![CI](https://github.com/shenbianshiyuan/exam-cram-tutor/actions/workflows/ci.yml/badge.svg)](https://github.com/shenbianshiyuan/exam-cram-tutor/actions/workflows/ci.yml)

**exam-cram-tutor** · 一本会跟着你的疑问越改越准的期末速成教程

> 把教材、课件和往年真题做成一本**单文件、离线可开、可交互**的期末速成 HTML 教程：按真题考频定重点 → 按知识依赖建知识树 → 逐节点写「知识点 → 真题讲解 → 自测题」→ 读到卡点当场提问，点「更新教材」就按你的疑问重写这一节和下面两代。

一个通用 [Agent Skill](https://agentskills.io)（`SKILL.md` + `references/` + `scripts/` + `assets/`），不绑定特定平台：WorkBuddy / CodeBuddy、Claude Code、Codex、Gemini CLI、Kimi CLI、OpenCode、Cursor 以及其他能「读指令文件 + 读写本地文件 + 跑 Python 3（3.8+，纯标准库）」的 agent 都能装。生成与离线改教程**不需要**联网、账号或 API key；在线「更新教材」才调用你本机已登录的 agent CLI。

> ### ✨ 让本机 agent 一句话帮你安装并配好桥接
> 直接复制下面这段话发给你的本机 agent（把 `shenbianshiyuan` 换成 GitHub 用户名，或换成你的本地目录路径）：
>
> ```text
> 请帮我安装并配置这个 skill：https://github.com/shenbianshiyuan/exam-cram-tutor （exam-cram-tutor，入口是 SKILL.md）。
> 1. 若它还没安装：优先用 npx skills add shenbianshiyuan/exam-cram-tutor -g -y（或克隆后在仓库目录运行 python scripts/install_skill.py --targets auto）安装到当前 agent 的 Skill 目录；手动放时保证目录名是 exam-cram-tutor、第一层就是 SKILL.md。
> 2. 阅读 SKILL.md，并按其中的本机桥接规则执行：以后我在本机让你用 exam-cram-tutor 生成期末速成教程时，默认桥接当前本机 agent 对应的命令行 CLI，在生成阶段就启动 scripts/tutor_bridge.py 并运行 --preflight --probe-auth 预检；需要的系统/后台权限或 agent 登录授权，请在生成教程时当场向我提出并协助我完成。
> 3. 请现在先做一次桥接环境自检（检查 python3/python 与 scripts/tutor_bridge.py --help 能否正常运行），完成后告诉我怎么开始使用。
> ```

![示例教程预览](docs/preview.png)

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
- **先定学情再动笔（两道闸门分开把关）**：第 4 步最多 3 问——① 目标分（及格 / 中上 / 冲高分）② 知识背景 / 先修基础 ③ 时间与范围，**必须先问并拿到回答**（只有本次明确说「不用问学情 / 按默认学情」才免提问，用 `standard` 为主 + `mid` 默认，**第 6 步仍确认**；说「重做一版 / 从零生成」不算免问）。第 6 步把「知识树 + 五星 + 放弃清单 + 抢分路径」给你确认后才写正文，只有你明确说「直接生成 / 不用确认 / 直接出成品」才跳过确认。`mode`（速览 / 标准 / 加强）按基础定，及格只砍难点与拔高子段；侧栏「放弃清单」页**固定生成**，统一收 0 级了解与战略放弃点（不进正文、速记卡和模拟卷，它们只考保留节点）。
- **三块式节点 + 四段式知识点**：每个知识点只写「知识点 → 真题及讲解（暖黄）→ 自测题（天蓝）」。知识点段按四段式：① 本节有新名词时逐块分行解释（源教材原话 → 符号定义 → 易懂解释：大白话点破后按需配一般例子或简洁内联图示；**零新名词可省略名词框**；教材未单列定义如实标注上下文用法、不伪造原话，同一概念全册只解释一次）→ ② 概念之间的联系（前置衔接融入此处）→ ③ 「必记」逐条标号换行（公式 / 定理 / 要点 / 思路，理科与文科标签词表各异）→ ④ 定理旁折叠「证明」按钮；定义 `.def` 靛蓝、公式 `.fml` 琥珀分色，LaTeX 离线矢量渲染，长定义按 `(a)(b)` 条款与句式分行不挤在一起。
- **先作答、后看解析**：选择题点选提交自动判对错（答错只留一个「记到疑问本」按钮）；填空 / 简答 / 计算 / 算法设计只放一个「答案解析」按钮，想直接看就看。
- **读不懂就当场问，当场进化**：每个节点旁「我有疑问」、右下角「✎ 提问」；疑问本里点「更新教材」，这一节连同下面两代一起重写，顶部出现「已按你的疑问重讲 · 维度 · 第 N 版」。
- **一本书都在一个 HTML 里**：侧栏知识树（滚动跟随高亮）、掌握度进度条（看完 40 + 理解 30 + 自测 30）、知识树地图、抢分路径数轴、考频分析（参考试卷 + 分值环形图）、考前速记卡、放弃清单、**每章末尾「下一章 / 下一站」跳转按钮**、打印样式、深色模式，离线双击即开。

## 快速开始

### 1. 安装 Skill（任选一种方式）

**方式 A：标准 Skills CLI（跨 70+ agent，需要本机有 Node/npm）**

```bash
# 全局安装到所有支持的 agent（默认软链；不想依赖源仓库可加 --copy）
npx skills add shenbianshiyuan/exam-cram-tutor -g -y
# 只装指定 agent，例如 Claude Code / Codex：
npx skills add shenbianshiyuan/exam-cram-tutor -g -a claude-code -a codex -y
```

**方式 B：自带跨 agent 安装脚本（纯 Python，无需 Node）**

先把仓库 `git clone` 到任意位置，或直接下载 [Release 标准 ZIP 包](https://github.com/shenbianshiyuan/exam-cram-tutor/releases/download/v1.0.0/exam-cram-tutor-v1.0.0.zip) 解压（已预置 `exam-cram-tutor/` 顶层目录名；若手动下载 GitHub 自动打包的 Source code zip，解压后请把外层文件夹改名为 `exam-cram-tutor`），再在仓库目录里运行：

```bash
# 先预览自动检测到哪些本机 agent（不写盘）
python scripts/install_skill.py --targets auto --dry-run
# 确认后正式安装到用户级 Skill 目录（更新已有版本加 --force，覆盖前自动备份）
python scripts/install_skill.py --targets auto
# 也可一次装进通用共享目录 ~/.agents/skills（Codex/Gemini/Kimi/OpenCode/Cursor 可读）
python scripts/install_skill.py --targets shared-agents
```

**方式 C：手动 `git clone` / 解压到指定宿主目录**

保证目录第一层就是 `SKILL.md`，且**目录名保持为 `exam-cram-tutor`**（`name` 必须与父目录名一致）：

```bash
git clone https://github.com/shenbianshiyuan/exam-cram-tutor.git ~/.workbuddy/skills/exam-cram-tutor   # WorkBuddy
git clone https://github.com/shenbianshiyuan/exam-cram-tutor.git ~/.claude/skills/exam-cram-tutor      # Claude Code
# 其他 agent 也可放进通用共享目录：
git clone https://github.com/shenbianshiyuan/exam-cram-tutor.git ~/.agents/skills/exam-cram-tutor
```

> 更多宿主目录映射（Codex、Gemini、Kimi、OpenCode、Cursor）与项目级安装 / `AGENTS.md` 引导块写法见 [`references/cross-agent.md`](references/cross-agent.md)。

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
├── THIRD_PARTY_NOTICES.md    # 内置 MathJax（Apache-2.0）第三方组件声明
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
│   ├── tutor_bridge.py       # 本机 127.0.0.1 桥接：页面「更新教材」交给本机 agent CLI 改 src 并重建（含 --preflight 预检）
│   ├── web_login_codebuddy.py # WorkBuddy 内置 CodeBuddy CLI（无 TUI）的浏览器授权登录脚本
│   └── subtree.py            # 查知识树 / 输出某节点的重写范围
├── assets/
│   ├── template.html         # HTML 外壳（CSS / JS / 侧栏 / 交互 / 打印 / 深色）
│   └── mathjax-tex-svg.js    # 内置 MathJax 3.2.2（Apache-2.0）离线公式渲染器，构建时内联进 HTML（成品 HTML 约 2.3 MB）
├── tests/
│   ├── test_safety.py        # 安全网回归测试（留存校验、结构门禁、桥接回滚/超时/越权还原、登录分流）
│   ├── test_spec_rules.py    # 口径裁决回归测试（权重折算、字数口径、SSOT 同步、硬错误退出码、外围页面规范）
│   └── test_cross_agent.py   # 跨 agent 回归测试（7 类 CLI 参数/登录/探针、模拟子进程端到端改写、stdin、安装脚本）
└── examples/                 # 示例源码（数据结构，2 章 8 节点，--strict 0 构建警告）；成品 HTML 不入库，见 docs/preview.png
```

## 构建门禁与回归测试

- **分层门禁**：安全/结构错误（`<script>`/事件属性/未闭合标签/缺 `details.quiz-a` 与 `.ans-key` 答案块/`data-answer` 缺失或越界/节点白名单外标签或 class/不安全 SVG）在**普通构建也会抛 `BuildError`、以退出码 `1` 失败且不写出坏 HTML**。教学规范问题（四段式顺序、`.term` 内序、字数区间 `skim ≤150 / standard 200–300 / deep 300–420`、速记卡每章 2–6 张且总量 12–60 张、模拟卷题干查重、指南页两个 `.howto` 且无表格、多选漏 `data-multi` 等）给警告：普通构建退出码 `0`，加 `--strict` 则以退出码 `2` 失败；正式交付必须 `--strict` 达到退出码 `0` 且 `no warnings`。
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
  → 带着随机 token（X-Bridge-Token）请求本机 127.0.0.1:8765 的 POST /rewrite
  → 桥接按疑问的知识点取「该节点 + 向下 rewriteDepth（默认 2）代」，写完整 prompt 到 src/.ect-rewrite/prompt.md（并复制到临时副本）
  → 拉起本机 agent CLI（默认超时 600s），cwd 为系统临时目录的隔离副本；agent 只在副本里改允许范围内 nodes/*.html 并写 .ect-rewrite/summary.json（含 resolvedIds）
  → 桥接验收副本：片段安全/结构、内容留存（真题与自测答案键都保护；换题须 replacedItems 声明；mode 升级节点允许末尾追加自测）、增量构建警告
  → 验收通过后才提交到实时 src/：只三方合并「允许范围内且实际改过」的节点（保留并发外部修改，重叠冲突中止不覆盖），忽略副本里的范围外/非节点改动；由桥接把改写的 skim 被问节点 mode 升为 standard，按 resolvedIds 标记已解决疑问，写入 revisions.json 并重建 HTML（继续带 bridge 配置）
  → 页面每 2 秒轮询 /job，成功后自动刷新，顶部出现绿色横幅「已按你的疑问重讲 · 第 N 版」；未列入 resolvedIds 的疑问仍显示「待重讲」
```

桥接启动时会把 `url` / `token` / `startCmd` / `agentLabel` / `loginCmd` 写进 `<src>/.ect-bridge.json`。之后在本机普通运行 `build_tutorial.py` 会**自动保留桥接配置**，不会把本机教程冲成「分享状态」；只有加 `--no-bridge` 才产出不带桥接的干净分享副本。`.ect-bridge.json`、`.ect-rewrite/`（含登录凭据与日志）都已在 `.gitignore` 里排除。

### 2. 新用户最快路径：生成教程时就自动桥接好（推荐）

当你在自己电脑上用任意 agent 调用本 skill 生成教程时，`SKILL.md` 第 8 步会**默认自动**完成桥接接入，不需要你先开口提要求：

1. **agent 自动跑预检**：构建 HTML 后运行 `tutor_bridge.py ... --preflight --probe-auth`（在系统临时目录做一次最小只读测试，不碰教程文件）。
2. **需要权限时，生成阶段就弹窗问你**：若沙箱/权限策略拦截后台常驻、监听 127.0.0.1 端口或拉起子进程，会在生成阶段触发宿主 agent 的原生权限确认框——**你在生成时直接点「允许」**，而不是以后在 HTML 里才发现不能用。
3. **agent 自动启动常驻桥接**：用宿主的后台任务机制（如 `run_in_background`）启动桥接（显式带当前宿主对应的 `--agent`），并把它重建好的 HTML 交给你。
4. **若本机 agent 命令行还没登录，生成阶段当场处理**（各 agent 略有差异）：
   - **Claude Code / Codex / 已登录的独立 CodeBuddy CLI**：你平时已经在终端登录用过的，凭据是通用的，预检直接通过 → **你零操作**。
   - **WorkBuddy 内置 CodeBuddy CLI**：桌面端登录和独立命令行凭据不互通，预检会报 `auth_required`。此时 agent 会直接在后台替你运行桥接给的 `loginCmd`（即 `web_login_codebuddy.py --out .../auth-session.json`），把打印出的 `https://www.workbuddy.cn/login?...` 链接发给你——**你只需点开网页、在浏览器里点一次确认授权**，凭据会自动写入工作区的 `.ect-rewrite/auth-session.json`，以后自动续期，不用再登录、也不用敲任何终端命令。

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
| `auth_required`（未登录 / 401） | 弹窗给一键复制的 `loginCmd` 和登录步骤：内置 CodeBuddy 会给出 `web_login_codebuddy.py --out ...`（运行后自动弹浏览器授权，无 TUI 也不用输入 `/login`）；其他 CLI 给终端登录命令。完成后点「我已完成登录，重试更新」。 |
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
python scripts/install_skill.py --list                          # 看各家 Skill 目录
python scripts/install_skill.py --targets auto                  # 自动检测本机有哪些 agent
python scripts/install_skill.py --targets claude,codex,gemini,kimi,opencode,cursor --force   # 已存在先备份再更新
python scripts/install_skill.py --targets shared-agents         # 装进通用 ~/.agents/skills（5 家可读）
python scripts/install_skill.py --targets codex --scope project --project-dir . --context-file ./AGENTS.md
```
内容完全一致的重复安装会自动跳过（幂等）；内容有差异时不加 `--force` 不覆盖（跳过并返回非零退出码），加 `--force` 会先备份再替换。脚本自动排除缓存与本地桥接配置。注意同一家宿主别同时装进它都会扫描的两个目录（如 `~/.gemini/skills` 和 `~/.agents/skills`）。

## 配色与字号：默认这套，本机 agent 可按你的习惯调

教程的默认配色（真题暖黄、自测/模拟卷天蓝、答案胶囊绿、浅色页面底、深色模式适配）与字号（正文 `17.5px`、选项与答案 `16.5px`、表格 `16px`、公式 `19px`）就是一套开箱即用、对比度协调的默认方案；**不做任何配置时渲染结果与默认完全一致**。

想换风格时，不用自己改 CSS，直接告诉你的本机 agent 即可，例如：
> 「把正文调到 19px、答案解析 18px，背景换成护眼米色，深色模式下对比再高一点」

agent 会修改该教程 `src/outline.json` 里的 `theme` 字段（支持正文/题干/选项与答案/表格/公式各自字号与行高，以及浅色 `colors`、深色 `darkColors` 两套色板覆盖），再运行 `python scripts/build_tutorial.py --src <src> --out <html>` 重新生成 HTML——本地普通构建会自动保留桥接配置，刷新页面就生效。删掉 `theme` 字段重新构建即恢复默认。

## 示例

效果见顶部 ![示例教程预览](docs/preview.png)（由 `examples/src/` 构建，2 章 8 个知识点）。为保持仓库轻量，**成品 HTML 不入库**，需要时在本地现场构建即可（生成的 HTML 已被 `.gitignore` 排除，不会误提交）：

```bash
python scripts/build_tutorial.py --src examples/src --out examples/数据结构-期末速成教程.html --strict --no-bridge
```

## 脚本速查

```bash
# 从零起一个新教程的 src 骨架
python scripts/init_tutorial.py --dir <src> --course "数据结构" --subject stem --target mid --exam-date 2027-01-08

# 构建（校验 stars / scorePath / analysis / rewriteDepth、.q-opts data-answer、标签平衡等）
python scripts/build_tutorial.py --src <src> --out <课程>-期末速成教程.html

# 在自己电脑上学习时启动本机桥接（随机 token；Ctrl+C 停止；默认桥接当前宿主本机 agent CLI）
python scripts/tutor_bridge.py --src <src> --out <课程>-期末速成教程.html --port 8765

# 生成/交付前预检（不启动常驻服务）：输出 JSON；加 --probe-auth 会在临时目录实测能否调通已登录的 agent
python scripts/tutor_bridge.py --src <src> --out <课程>-期末速成教程.html --preflight --probe-auth

# WorkBuddy 内置 CodeBuddy CLI 浏览器登录（自动弹网页确认授权，把凭据写到指定文件，无需 TUI）
python scripts/web_login_codebuddy.py --out <src>/.ect-rewrite/auth-session.json

# 生成只发给别人看的干净分享副本（不含 bridge、不保留本地桥接配置）
python scripts/build_tutorial.py --src <src> --out <分享版.html> --no-bridge

# 查知识树 / 某节点的重写范围（第 0–N 代 + skipped）
python scripts/subtree.py --src <src> --kp kp-1-2 --with-html
python scripts/subtree.py --src <src> --tree
```

- 脚本只用 Python 标准库（3.8+），Windows / macOS / Linux 通用；`python` 或 `python3` 均可。
- 模板只引本地 HTML / CSS / JS，不引外部图片或 CDN；数学公式用 LaTeX 书写（行内 `$...$`、独立 `<div class="formula">$$...$$</div>`），由构建时内联的 MathJax `tex-svg`（Apache-2.0，文件位于 `assets/mathjax-tex-svg.js`）离线渲染成矢量 SVG，不依赖外部字体；定义包 `<span class="def">`、公式包 `<span class="fml">` 分色突出，颜色随 `outline.json.theme` 联动；不联网调模型，重写由本机桥接交给本机 agent 完成。

## 常见问题

**没传真题能做吗？** 能。agent 会先联网找公开卷；找不到就按课件 / 作业 / 教材估权重，并在考频分析页标「低置信度 / 估计」。之后补上本校卷可以重算。

**全是扫描版 PDF / 拍照怎么办？** agent 会先探测文本层；读不出会如实告诉你，请先把关键页转成文字 / Markdown 再继续，绝不猜内容。

**要装什么依赖吗？** 不需要 Python 第三方库，只需要 Python 3.8+（纯标准库）和现代浏览器；想点「更新教材」自动重写时，本机还需有可调用的 agent 命令行（如 WorkBuddy 内置 CodeBuddy、Claude Code、Codex）并用 `tutor_bridge.py` 启动桥接。

**本机生成的教程为什么提示「分享状态」？** 只可能两种原因：HTML 是用不带桥接的方式生成的（或加 `--no-bridge` 生成的分享版），或桥接进程已经关闭。桥接运行期间会把连接信息记在 `src/.ect-bridge.json`，之后普通重建不会丢桥接；要给别人的分享件加 `--no-bridge` 即可。

**为什么本机已登录 WorkBuddy，桥接调内置 CodeBuddy CLI 还是提示要登录？** 内置 CLI 用的是桌面账号外部链路认证（`account-scoped-external-link`），独立拉起的命令行子进程读不到桌面加密的登录态；而且它只打包了无界面内核（`codebuddy-lite-wb.mjs`），直接 `node bin/codebuddy` 会报找不到 `../dist/codebuddy`，进不去交互式 `/login`。所以弹窗里的登录命令（`loginCmd`）直接指向 `scripts/web_login_codebuddy.py --out .../auth-session.json`：运行它（或让 agent 在后台替你跑）会自动打开浏览器走官方授权，把凭据写到该工作区文件，桥接子进程通过 `CODEBUDDY_AUTH_FILE_PATH` 读取它。登录一次即可，之后自动续期；也可配置 `CODEBUDDY_AUTH_TOKEN` / `CODEBUDDY_API_KEY`。

**把 HTML 发给别人，对方点「更新教材」能用吗？** 单个 HTML 文件不带 `src/` 源码、也不该消耗你的模型额度。分享时建议用 `python scripts/build_tutorial.py --src <src> --out <分享版.html> --no-bridge` 生成干净副本：对方看到的是只读的「分享状态」提示，不会弹你的本机路径。若你直接把带 `src/` 的目录发给别人，对方在自己电脑上启动桥接（`python scripts/tutor_bridge.py --src <src> ...`）后就能在他自己的电脑上更新他自己的副本。

**可以打印吗？** 可以。打印时答案全部展开、按钮和侧栏隐藏，适合打出来考前过。

## 问题反馈与建议

欢迎使用和提意见！无论是 **Skill 生成流程不好用、构建报错、桥接连不上某个 CLI、参数模板需要更新**，还是功能建议，都欢迎反馈：

- **GitHub Issues（推荐，便于公开追踪与去重）**：<https://github.com/shenbianshiyuan/issues>（已附 Issue 模板）
- **邮件反馈**：<mailto:3076687299@qq.com>（标题建议写 `[exam-cram-tutor] 简要问题描述`）

反馈时请尽量附上以下信息，能大幅加快定位：
1. 操作系统与 Python 版本（`python --version`），以及使用的宿主 / agent CLI 类型与版本；
2. 报错时的完整命令行、终端输出或 `src/.ect-rewrite/agent.log` 末尾片段；
3. 如果与「更新教材」桥接有关，附上预检结果：
   `python scripts/tutor_bridge.py --src <src目录> --out <html路径> --preflight --probe-auth`
   （输出里的 `loginCmd` / `startCmd` 请自行确认是否需要保留本机路径后再贴出）。

> **隐私提醒**：反馈或截图时**请勿粘贴** `.ect-rewrite/auth-session.json`、桥接 `token`（HTML 内 `__ECT_BRIDGE__` 中的长随机串）或你的 API Key；如果日志里带有这些字段，请打码后再发。
> 注意：HTML 页面里的「✎ 提问 / 我有疑问」是给**你那本教程的知识点内容**提疑问用的，不是本开源项目的反馈入口。

## 许可证与第三方组件

- 本项目自身的代码、脚本与文档采用 [MIT License](LICENSE)。
- 内置离线公式渲染器 **MathJax 3.2.2**（`assets/mathjax-tex-svg.js`）采用 **Apache License 2.0**，详见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 与 [`LICENSES/Apache-2.0.txt`](LICENSES/Apache-2.0.txt)。
