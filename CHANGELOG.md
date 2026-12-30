# Changelog

本项目的显著变更记录在此文件。首个公开版本对应 Git tag `v1.0.0`。

## [1.3.0] - 2026-12-30

本版本合并了原内部候选 v1.3.0（知识树分层与深度基础）与 v1.4.0（讲解六要素标准）两轮迭代，保留 v1.2 全部安全与授权门槛，以及真题/自测规范。

### 知识树分层、篇幅下限与关联结构（原 v1.3.0）

- **正文字数下限化（C1）**：默认 `skim ≥80 / standard ≥200 / deep ≥300` 字，取消硬上限；新增可选 `outline.json.wordBudgets` 自定义 `[下限, 上限]`（上限 `null` 不限，非法格式报 `BuildError`）。统一计数排除 `<table>` 与 `.formula` 子树（连同既有 `proof` 与 SVG），避免步骤表/公式挤占解释文字。同步清除桥接 `skim` 升级提示里写死的 `200–300 字`；因字数产生的新警告不再在超长扩写时误杀桥接提交。
- **图示与逐步演算（C2/C3）**：四段式后、首个 `.past-q` 前允许放可选演算/图示块（SVG、步骤表、独立公式框、`ol.steps`），结构/切分/时序/多步演算类节点要求至少用一种；计算/推导/证明题解析写完整代入与分步过程，不设上限。
- **可选跨章串讲页（C4）**：支持 `pages/synthesis.html`（`group: "串讲"`，排在 `mock` 前），写跨章主链路图与综合大题模板；构建器检查其含 SVG 与表格且不放 `.quiz-item`。
- **前置依赖落地（C5）**：新增节点级 `prereq`（校验 id 存在与不自指），生成节点页头先修跳转链接，写入地图 `TREE_JSON`；地图绘制虚线前置依赖并在侧栏展示「先修/后续」跳转列表。
- **放弃清单背景速览（C6）**：`dropped[]` 支持可选 `note` 字段，在固定自动生成的 `#dropped` 页新增「背景速览（了解即可）」列；仍不进知识树、正文、速记卡、模拟卷与权重。未写 `note` 时保持原三列布局。
- **知识树分层与子树重写上下文（C7）**：修正「一章 1–4 个考点 + 全课 15–40 个小模块」把树压平成深度 1 的规则与 JSON 示例（现明确一级主题父节点 + 二级细分考点子节点，15–40 含父子，推荐章下 2–3 层）；构建器对 ≥10 节点且非叶节点稀少的平铺树给警告。`subtree.py` 输出新增 `context`（父链/兄弟/前置关联节点）；在线桥接 prompt 自动附上「只读上下文节点」正文供对齐术语（不改 `allowed` 白名单，范围外文件仍不会提交）。

### 讲解透彻度六要素（原 v1.4.0）

重写「知识点讲解部分」的写作标准，让讲解真正讲透；**知识树分层更新机制、桥接在线进化闭环、v1.2 全部安全同意门槛与真题/自测规范一字未改**。

- **总纲与讲解六要素**：定位由「看完马上做题拿分，而不是讲得全」升级为「先按动机 → 直觉与具体数字 → 机制逐步（带理由）→ 形式化与适用前提 → 边界/类比失效处/易错 → 考场落点与自检讲透，再落到拿分」。三块结构与四段式顺序名称不变，重定义每段教学职责：概念联系 3–6 句机制主线（含父主题/先修衔接）、`.plain` 取消 ≤25 字与二选一硬限并要求类比失效处、必记公式/思路附适用条件且每节至少 1 条「易错」或「边界」、可选演算块须给「做什么/为什么/怎么验」并与正文自洽。
- **分档深度与自检清单**：`skim/standard/deep` 明确讲解深度差异（字数下限沿用 v1.3 的 80/200/300，不设硬上限）；新增 §2.4 六要素分档表与 10 条自检清单，同步进 `writing-guide.md` 的 SSOT 母本与在线重写 agent 规则。
- **桥接双确认与可见性补齐**：① 交付第 8 步要求用 `AskUserQuestion` 等提问工具主动询问是否开启在线桥接，不再允许默默略过；② 本机未开启桥接的普通 HTML 带 `shareOnly:false` 与本地启动命令，读者点「更新教材」弹开启引导窗（不再误报「分享状态」只弹 toast），`--no-bridge` 分享副本带 `shareOnly:true` 弹分享说明与一键复制疑问清单；③ 在线改写前前端强制弹「确认本次改写范围」清单，后端 `start_rewrite` 在解析 CLI 前校验 `confirmed:true` 与 `scopeIds`，不符返回 `scope_confirm_required` / `scope_changed`，把「先确认范围再改」变成代码门禁。全程仍不自动启动任何服务或子进程。
- **轻量构建门禁**：`fragment_hard_errors` 扫描 `$...$` / `$$...$$` 内 `0x00–0x1F` 控制字符并报 `BuildError`（防 LaTeX 反斜杠转义损坏导致的 `Math input error`）；`fragment_teaching_warnings` 对讲解段「显然 / 易知 / 同理可得 / 直接得」给教学警告（不影响真题/自测解析）。
- **参考标准**：借鉴 GitHub 上 `universal-examprep-skill`（First look / 每行理由）、`claude-skill-explain`（具体到抽象 / Worked Example / 忠实度自检）、`zero-anxiety-study-skill`（整数算例 / 易错点）、`karpathy-explain-skill`（类比失效处 / 最小图示）、`PeterFlow/learn`（分档深度）的单段解释写法，不引入其会话循环或课程工作区机制。

## [1.0.0] - 2026-12-24

首个公开开源版本。

- 修复英文 / 欧洲语言 Windows（默认代码页 `cp1252`）下 CLI 输出中文 JSON（如 `--list-agents`、`install_skill.py --list`、`--preflight`）触发 `UnicodeEncodeError` 的问题：所有 CLI `main()` 入口统一将 `stdout`/`stderr` 重设为 UTF-8（`errors="replace"`）。
- 跨 agent 测试桩改为按字节读取 stdin 并以 UTF-8 解码、stdout/stderr 显式 UTF-8；新增强制 `PYTHONIOENCODING=cp1252` 环境的永久回归测试（测试总数 69 个）。
- GitHub Actions 矩阵调整为 `ubuntu-latest` / `macos-latest` / `windows-latest` × Python 3.12/3.13，另在 `ubuntu-22.04` 跑真实 Python 3.8 运行时验证（Ubuntu 26.04 已不提供 3.9 预编译包）。
- **通用 Agent Skill 形态**：遵循 Agent Skills 开放规范（`SKILL.md` + `references/` + `scripts/` + `assets/`），纯 Python 3.8+ 标准库、无第三方 pip 依赖；产出单文件离线交互 HTML（内置 MathJax 3.2.2）。
- **9 步流程与 2 道闸门**：材料盘点 → 学科分类 → 真题分析（`calc_weights.py`，外部卷 S 分子分母 ×0.6 而 F 不变）→ 学情闸门（`targetScore` / `dropped` 初稿 / mode 分配规则）→ 考点整合（`shares` / `totalPts`）→ 知识树落 `mode` + 确认闸门 → 写内容 → `--strict` 0 警告交付 → 提问重写。
- **写作与外围规范统一**：`references/writing-guide.md` 为唯一手写规则母本（SSOT），`scripts/sync_rules.py` 同步至 `SKILL.md` 与桥接 agent 规则并支持 `--check` 防漂移；统一字数口径、名词块内序、`.terms` 零新名词可省、仿写来源不带年份、速记卡每章 2–6 张且总量 12–60 张、模拟卷整题整合真题/习题且题干查重、饼图百分比 + 未涵盖「其他」+ 圆心覆盖率。
- **分层构建门禁**：安全/结构错误普通构建亦抛 `BuildError`（退出码 1）且不写出坏 HTML；教学规范问题给警告（普通构建退出码 0，`--strict` 退出码 2）。多选前端按 `data-answer` 长度自动兜底。
- **跨 agent 在线与离线闭环**：本机 `127.0.0.1` 桥接带随机 token 鉴权，隔离副本改写 + 内容留存校验 + 三方合并保留并发修改 + 失败全量回滚；内置 `codebuddy`（含 WorkBuddy 内置版）、`claude`、`codex`、`gemini`、`kimi`、`opencode`、`cursor` 7 类 profile，支持 `--agent-profiles` 外部 JSON 与 `{stdin}` 等占位符，所有内置 profile 支持 `--preflight --probe-auth` 登录预检；`scripts/install_skill.py` 支持跨 agent 自动安装（幂等、`--force` 先备份、软链回退复制、幂等上下文引导块）。外部 CLI 真机验证状态见 `references/cross-agent.md`。
- **发布工程**：GitHub Actions 覆盖 Windows / Ubuntu / macOS × Python 3.12/3.13 + Ubuntu 22.04 Python 3.8，68 个回归测试全部通过，官方示例 `--strict` 0 警告且无待填占位；补齐 MathJax 的 Apache-2.0 第三方许可证声明。
- **反馈渠道**：README、SKILL.md 与 `.github/ISSUE_TEMPLATE/bug_report.md` 提供 GitHub Issues 与邮箱反馈入口及敏感信息脱敏提示。
- **跨平台编码兼容**：所有 CLI `main()` 入口统一将 `stdout`/`stderr` 设为 UTF-8（`errors="replace"`），修复英文 / 欧洲语言 Windows（默认 `cp1252`）下输出中文 JSON 崩溃的问题；新增强制 `PYTHONIOENCODING=cp1252` 环境的回归测试（测试总数 69 个）。
- **跨平台 CI**：GitHub Actions 矩阵覆盖 Windows / Ubuntu / macOS × Python 3.12/3.13，并在 `ubuntu-22.04` 运行真实 Python 3.8 验证。
