# Changelog

本项目的显著变更记录在此文件。首个公开版本对应 Git tag `v1.0.0`。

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
