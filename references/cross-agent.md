# 跨 Agent 通用性指南（安装、宿主执行、在线桥接与离线兜底）

本 skill 的核心产物是**离线单文件 HTML + 纯标准库 Python 脚本 + Markdown 规则**，不绑定特定模型 API、云端服务或某一家宿主。

## 一、三层通用性：哪些天然通用，哪些需要适配

| 层级 | 通用程度 | 怎么用最稳 |
|---|---|---|
| **1. 产出的 HTML 教程** | 100% 通用 | 任何浏览器离线双击打开；分享给别人用 `--no-bridge` 构建干净副本 |
| **2. 宿主内跑 Skill（生成教程、对话里贴疑问改教材）** | **全宿主通用** | 支持 Skill 目录的宿主放入对应目录即可；不支持的把入口路径写进 `AGENTS.md` / `CLAUDE.md` / `GEMINI.md`（或直接用 `install_skill.py --context-file` 自动写入幂等指引块） |
| **3. HTML 内点「更新教材」→ 本机桥接调 CLI 重写** | 内置 7 类 profile，其余可配置 | 宿主在线时用 `--agent <类型>` 指定当前宿主；未内置的 CLI 用 `--agent-cmd` 或 `--agent-profiles` 自定义 |

**任意宿主都能用的底线方式（离线兜底）**：只要当前 agent 能读写本地文件、能跑 Python，它就能完成第 1–8 步；读者提问后即使不启动桥接，也可以把疑问整理成 `questions-<课程>.json` 或直接贴回对话，由当前宿主 agent 按 `question-loop.md` 改写 `src/nodes/*.html`，再跑 `python scripts/build_tutorial.py --src <src> --out <html> --strict` 重建（0 警告交付）。在线桥接只是把这一步自动化了。

## 二、各 Agent 的 Skill 安装位置与调用方式

`SKILL.md` 只使用通用 frontmatter 字段（`name`、`description`、`license`），其中 `name: exam-cram-tutor` 满足小写字母+连字符且与目录名一致，`description` 长度也在各家上限内，符合 Kimi / OpenCode / Cursor 等严格的 frontmatter 校验。

| 目标 key | 用户级 Skill 目录（默认） | 项目级 Skill 目录 | 触发 / 调用提示 | 对应上下文文件（引导兜底） |
|---|---|---|---|---|
| `workbuddy` | `~/.workbuddy/skills/exam-cram-tutor` | `.workbuddy/skills/...` | 自然语言描述或技能选择 | `AGENTS.md` |
| `claude` | `~/.claude/skills/exam-cram-tutor` | `.claude/skills/...` | 模型自动匹配 description 或显式调用 skill | `CLAUDE.md` |
| `codex` | `~/.codex/skills/exam-cram-tutor`（亦支持 `~/.agents/skills`） | `.agents/skills/...` | 模型自动匹配或显式提及 skill | `AGENTS.md`（全局在 `~/.codex/AGENTS.md`） |
| `gemini` | `~/.gemini/skills/exam-cram-tutor` | `.gemini/skills/...` | 模型自动触发；`/skills list` 查看（工作区技能需信任目录，用户级不受信任限制） | `GEMINI.md` |
| `kimi` | `$KIMI_CODE_HOME/skills`（未设环境变量时 `~/.kimi-code/skills`）或 `~/.agents/skills` | `.kimi-code/skills` 或 `.agents/skills` | `/skill:exam-cram-tutor` 或自然语言 | `AGENTS.md`（全局在数据根 `AGENTS.md`） |
| `opencode` | `~/.config/opencode/skills`（也读 `~/.claude/skills`、`~/.agents/skills`） | `.opencode/skills/...` | 原生 `skill` 工具按需加载；权限里 `skill` 不能为 `deny` | `AGENTS.md` |
| `cursor` | `~/.cursor/skills`（或 `~/.agents/skills`） | `.cursor/skills` 或 `.agents/skills` | Agent 判断触发或手动斜杠调用 | `AGENTS.md` / `.cursor/rules/*.mdc` |
| `shared-agents`（安装脚本专用） | `~/.agents/skills/exam-cram-tutor` | `.agents/skills/...` | 一次安装同时被 Codex、Gemini、Kimi、OpenCode、Cursor 读到（Claude Code 不读此目录） | `AGENTS.md` |

> 注意：不要同时往同一个 agent 会重复扫描的两个目录装同名 Skill（如同时装 `~/.gemini/skills` 和 `~/.agents/skills`），否则可能在列表里重复或互相遮蔽。每个宿主选一个目录装即可。

### 用安装脚本一键安装（推荐）

```bash
# 查看所有目标目录映射
python scripts/install_skill.py --list

# 自动检测本机已安装/已有配置目录的 agent 并安装（复制模式）
python scripts/install_skill.py --targets auto

# 指定多个目标安装到用户级目录；已存在的旧版本加 --force（会先自动创建 .bak-时间戳 备份再替换）
python scripts/install_skill.py --targets claude,codex,gemini,kimi,opencode,cursor --force

# 一次装进通用共享目录 ~/.agents/skills（适配 5 家）
python scripts/install_skill.py --targets shared-agents

# 项目级安装 + 在项目 AGENTS.md 写入引导块（支持 markers 幂等更新，不会重复追加）
python scripts/install_skill.py --targets claude,codex --scope project --project-dir . --context-file ./AGENTS.md

# 只想在指定目录生成 / 预览 / 用软链接
python scripts/install_skill.py --targets claude --target-dir D:/my-skills --dry-run
```

安全规则：复制安装自动排除 `__pycache__`、`*.pyc`、`.git`、`.ect-bridge.json`、`.ect-rewrite`；**与源内容完全一致的重复安装自动识别为 `already_installed` 跳过（幂等，退出码 0）**；目标内容有差异时不加 `--force` 绝不覆盖（跳过并以退出码 3 报告）；`--force` 覆盖前先备份并校验备份 `SKILL.md` 存在，先写临时目录再原子改名。`--link` 软链在 Windows 权限不足时自动回退为复制并提示。脚本在多个目标下写同一个 `--context-file` 时只写一次。

## 三、在线桥接支持的 Agent CLI 矩阵（参数来源与实测状态）

桥接 `scripts/tutor_bridge.py` 内置 7 个 CLI 家族的 profile（`scripts/agent_profiles.py`）：

| `--agent` key（别名） | 非交互 argv 尾部（executable 之后） | 登录命令 `loginCmd`（由 `login_tail` 生成） | 参数依据与验证状态 |
|---|---|---|---|
| `codebuddy`（`workbuddy`/`wb`；找到 `cbc` 时 mode 记为 `cbc`；PATH 没有则回退 `codebuddy-bundled`） | `-p --permission-mode acceptEdits --tools Read,Edit,Write --allowedTools Read,Edit,Write --no-session-persistence <短提示>` | 独立版运行交互 CLI；内置版 `codebuddy-bundled` 走 `web_login_codebuddy.py --out .../auth-session.json` | 本 skill 既有逻辑，已有回归测试与 WorkBuddy 实测路径 |
| `claude`（`claude-code`） | `-p --permission-mode acceptEdits --allowedTools Read,Edit,Write <短提示>` | `claude`（进入后按提示 `/login` 或按引导登录） | 既有逻辑；argv 按 Claude Code CLI 公开参数核对 |
| `codex`（`codex-cli`） | `exec --sandbox workspace-write --skip-git-repo-check <短提示>` | `codex login` | argv 既有逻辑 + OpenAI 官方 Codex CLI 文档核对 |
| `gemini`（`gemini-cli`） | `--approval-mode=auto_edit --skip-trust -p <短提示>` | 运行 `gemini` 进入首次授权或 `/auth` | **官方文档核实**（geminicli.com CLI reference / headless docs）；未经真机账号实测，经严格参数校验的模拟子进程测试 |
| `kimi`（`kimi-code`/`kimicode`） | `-p <短提示>`（**刻意不加 `--yolo`/`--auto`**） | `kimi login`（RFC 8628 设备码 OAuth，无需 TUI） | **官方文档核实**（Kimi Code CLI `kimi 命令` 参考：`-p` 与 `--yolo`/`--auto`/`--plan` 互斥，`-p` 固定走 `auto` 权限）；模拟子进程验证 |
| `opencode`（`open-code`） | `run --auto <短提示>` | `opencode auth login` | **官方文档核实**（opencode.ai CLI / permissions docs）；模拟子进程验证 |
| `cursor`（`cursor-agent`） | `-p --force --output-format text <短提示>`；二进制先找 `cursor-agent`，显式指定 `--agent cursor` 时再尝试 `agent` | `cursor-agent login`（若用 `agent` 二进制则 `agent login`） | **官方文档核实**（cursor.com CLI headless / login docs）；模拟子进程验证 |

> 诚实声明：本 skill 自动化测试里的 CLI 验证是在**临时 PATH 下放置模拟各 CLI 参数行为的可执行脚本**完成的（验证桥接传参、`-p` 非交互调用、stdin/参数占位、登录探针解析、隔离副本改写、白名单合并、回滚与超时），**不代表已在本机真实账号登录下连通外部厂商服务**。在真实机器上第一次使用某 CLI 前，请跑下面预检并在未登录时按 `loginCmd` 登录。

各 CLI 特殊注意事项：
- **Gemini CLI**：位置参数（不带 `-p`）默认进交互模式，因此桥接**必须**把 prompt 放在 `-p` 后。`--approval-mode=auto_edit` 自动批准文件编辑而不放开全部 Shell 审批；`--skip-trust` 跳过临时隔离副本的文件夹信任弹窗。
- **Kimi Code CLI**：`-p` 非交互模式固定使用 `auto` 权限策略（不弹人工审批，静态 deny 规则仍生效），叠加 `--yolo`/`--auto` 会直接拒绝启动，所以模板里绝不能加这两个 flag。子进程环境保留 `KIMI_CODE_HOME`，所以改过数据根的用户登录凭据和配置照样生效。
- **Codex**：原生 Windows 上 `--sandbox workspace-write` 的沙箱实现随 Codex 版本变化；若在个别环境报沙箱不支持，可用下方 `--agent-profiles` 把 `codex` 的 `args` 改成本机 `codex exec --help` 支持的参数。桥接本身已在系统临时目录的隔离副本运行，并且**只把列出的 `nodes/*.html` 的合格改动合并回正式 `src/`**。
- **Cursor CLI**：若团队策略禁用了 headless 或禁用了 `Run Everything`（`--force` 会被策略拒绝），可去掉 `--force` 只保留 `-p`（官方说明 print 模式下工作区内文件编辑本身无需 `--force` 即可执行，只是未授权命令会被拒——而本 skill 的子 agent 只改 HTML 文件）。Cursor 编辑器本体作为宿主跑 Skill 则完全不依赖这条 CLI。

## 四、桥接解析顺序、宿主显式指定与通用调用约定

### 解析优先级
1. **`--agent-cmd` 或环境变量 `ECT_AGENT_CMD`**（最高优先，走 `mode == "custom"`）。
2. **`--agent` 或环境变量 `ECT_AGENT`**：支持上面任一 key 或别名（不区分大小写）；**显式指定了某 `--agent` 但该 CLI 不在 PATH 上时，会明确报错并给出 bins 列表**，不再静默退回别家 CLI（避免用错账号/额度）。
3. 未显式指定时：**已验证的宿主会话环境变量识别**（WorkBuddy/CodeBuddy 的 `WORKBUDDY_PRODUCT_NAME` 等 → Claude 的 `CLAUDECODE` 等 → Codex 的 `CODEX_THREAD_ID`/`CODEX_SANDBOX`/`CODEX_HOME`）→ 依次尝试 PATH 上的 `codebuddy/cbc → claude → codex → gemini → kimi → opencode → cursor-agent`（`codebuddy` 找不到时尝试 WorkBuddy 内置 CLI）。

> **给当前宿主 agent 的执行建议**：环境变量无法可靠区分所有宿主（例如 `KIMI_CODE_HOME` 是配置目录变量、用户可能全局 export，因此不拿它当「当前正在 Kimi 里运行」的判据）。所以本 skill 文档要求：**在宿主内启动桥接/预检时显式带上当前宿主的 `--agent`**——Gemini CLI 内传 `--agent gemini`，Kimi CLI 内传 `--agent kimi`，OpenCode 内传 `--agent opencode`，Cursor 内传 `--agent cursor`（若 `cursor-agent` 不在 PATH 而装的是 `agent`，桥接在显式指定时会自动尝试 `agent`）。桥接会把解析结果固定写进 `startCmd` 和 `.ect-bridge.json`，从系统终端重启桥接也不会认错 agent。

### 工具名中立的安全约束
子 agent prompt 不再写死「只能用 Read/Edit/Write、禁止 Bash」：
- **要求**：只用当前环境自带的文件读取、编辑或补丁工具（如 Read/Edit/Write、edit/write/patch、apply_patch 等）改列出的 `nodes/*.html` 和写 `.ect-rewrite/summary.json`；严禁跑构建/测试脚本、Python 或联网，除补丁编辑外不执行 Shell。
- **真正的安全边界在桥接代码里**：子进程 cwd 是系统临时目录的隔离副本；提交时只有任务允许范围内、实际改动且通过结构/安全校验（无 script/事件属性/白名单外 class/标签闭合/答案块完整）和内容留存校验的 `nodes/*.html` 才会三方合并回正式 `src/`；改 `outline.json`、`pages/`、越权改自测答案或引入新构建警告都会回滚或不提交。Claude / CodeBuddy 的 argv 还额外带 `--allowedTools` / `--tools` 限制可用工具。非 stdin 模式下子进程 `stdin` 接到 `DEVNULL`，防止误起交互输入挂死到超时。

### 预检与登录（所有内置 profile 通用）
```bash
python scripts/tutor_bridge.py --src <src> --out <html> --agent gemini --preflight --probe-auth
```
- 内置 profile 的 `--probe-auth` 会把参数里的短提示词替换成最小只读自检 prompt（「请只回复两个字：就绪」），在系统临时目录运行：输出含 `就绪` → `probeStatus: "ok"`；命中 401/unauthorized/未登录等正则 → `"auth_required"`（附 `loginCmd`）；命中权限关键词 → `"permission_denied"`；超时 → `"timeout"`。对配置档支持 `prompt_via: "stdin"` 的 agent，探针文本也通过 stdin 传入。
- 自定义 `--agent-cmd`（`custom`）默认**不做**自动探针（返回 `skipped_custom`），因为不知道它的参数模板怎么传探针文本；如确认模板支持 `{prompt}` 占位，可在 profiles JSON 里给 `"custom": {"supports_probe": true}` 或设 `ECT_PROBE_CUSTOM=1` 开启。
- 在 HTML 里点「更新教材」遇到未登录时，权限弹窗会展示预检/桥接返回的同一个 `loginCmd`；自定义命令可通过环境变量 `ECT_AGENT_LOGIN_CMD` 指定登录命令字符串。

## 五、接入未内置的 CLI（两种方式）

### 方式 1：快速接一次性命令 `--agent-cmd` / `ECT_AGENT_CMD`
占位符（不写任何占位符时，默认把短提示词拼到命令最后）：
- `{prompt_file}` → 相对当前工作目录的任务文件路径 `.ect-rewrite/prompt.md`（推荐让 agent 自己去读文件，避开 Windows 命令行长度限制）
- `{prompt}` → **短提示词文本**（提示 agent 去读 `prompt.md` 并只改指定文件、写 `summary.json`）
- `{full_prompt}` → 完整 prompt 全文内联到该参数（长文本不推荐在 Windows 上内联到 argv）
- `{stdin}` → 单独占一项时从命令行移除，桥接把**完整 prompt 全文从 stdin 管道传入**（也可设 `ECT_AGENT_STDIN=1` 开启自定义命令 stdin 模式）

示例：
```bash
# 某支持 -p 与只读 prompt 文件引导的 CLI
python scripts/tutor_bridge.py --src <src> --out <html> \
  --agent-cmd 'myagent -p {prompt} --auto-edit'

# 某通过 stdin 接收完整 prompt 的 CLI
python scripts/tutor_bridge.py --src <src> --out <html> \
  --agent-cmd 'myagent run {stdin}' --preflight
```

### 方式 2：`--agent-profiles` 配置文件（推荐，可复用、可改登录与安装元数据）
按顺序加载并合并外部 JSON：显式 `--agent-profiles <path>` > 环境变量 `ECT_AGENT_PROFILES` > 默认文件 `~/.exam-cram-tutor/agents.json`（存在才读）。JSON 根对象可直接是「profile 名 → 字段」映射，也可包一层 `{"profiles": {...}}`。每个 profile 支持字段：

| 字段 | 类型 / 说明 |
|---|---|
| `label` | 显示名（写到页面桥接标签里） |
| `aliases` | 字符串列表，`--agent` 别名 |
| `bins` | PATH 上查找的可执行名列表（如 `["qwen"]`）；或 `bin_path` 写绝对可执行路径 |
| `args` | **可执行文件之后**的参数数组（占位符同上 `{prompt}` / `{prompt_file}` / `{full_prompt}` / `{stdin}`）；也接受完整 `argv` 数组写法（首元素自动当 `bins`） |
| `prompt_via` | 可选 `"stdin"`，等价于使用 `{stdin}` 从标准输入传全文 |
| `login_tail` | 登录命令参数（拼在可执行文件后），如 `["login"]`、`["auth","login"]`；也可直接写 `login_cmd` 字符串（支持 `{bin}`） |
| `supports_probe` | 是否允许 `--preflight --probe-auth`（内置 profile 均 true；`custom` 默认 false） |
| `explicit_extra_bins` | 仅在显式指定 `--agent` 时才额外尝试的二进制名（如 Cursor 的通用名 `agent`） |
| `fallback_profile` | 找不到可执行文件时的回退 profile key（内置 `codebuddy` 回退到 `codebuddy-bundled`） |

示例（接 Qwen Code 或任意自定义 CLI，并把本机 Codex 的 Windows 沙箱参数按实际情况覆盖）：
```json
{
  "qwen": {
    "label": "Qwen Code",
    "aliases": ["qw"],
    "bins": ["qwen"],
    "args": ["-p", "{prompt}", "--yolo"],
    "login_tail": [],
    "supports_probe": true,
    "host_env": []
  },
  "codex": {
    "label": "OpenAI Codex",
    "bins": ["codex"],
    "args": ["exec", "--sandbox", "workspace-write", "--skip-git-repo-check", "{prompt}"],
    "login_tail": ["login"],
    "supports_probe": true
  }
}
```
保存为 `~/.exam-cram-tutor/agents.json` 后：
```bash
python scripts/tutor_bridge.py --list-agents                 # 查看全部 profile 与本机可用状态
python scripts/tutor_bridge.py --src <src> --agent qwen --preflight --probe-auth
python scripts/tutor_bridge.py --src <src> --out <html> --agent qwen
```
> 外部 JSON 里写的 `user_skill_dir` 目前只作元数据记录，`install_skill.py` 的安装目标目录来自内置表；非内置目录的 Skill 安装请用 `install_skill.py --target-dir <你的 skills 目录>` 或 `--context-file` 引导。

## 六、宿主内执行 Skill 时的降级能力（已有设计，跨 agent 通用）

- `AskUserQuestion` 弹窗只在部分宿主提供：`SKILL.md` 已规定「优先一次 `AskUserQuestion` **或一条消息**问完并停下等回答」，无该工具的 agent 直接发消息即可。
- PDF / PPT / 扫描件解析：宿主有文档读取工具就用；没有则按 `material-intake.md` 如实请用户先转文本 / Markdown，不伪造读过的内容。
- 联网检索真题：宿主没有搜索工具时自动降级，按教材/课件估计权重并在考频页如实标低置信度（`exam-analysis.md`）。
- 长上下文与多文件写作：所有格式红线都由 `build_tutorial.py --strict` 机械兜底；在线桥接还有增量警告门禁与内容留存校验，模型风格差异不会把坏 HTML 交付给用户。
