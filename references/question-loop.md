# 提问 → 近层子树重写（操作手册）

流程第 9 步。读者读到卡点，当场记下疑问；点「更新教材」或把 `questions.json` 发回对话，按疑问把**提问节点 + 向下 `rewriteDepth`（默认 2）代**一起重写。

## 1. 链路总览

```
页面「我有疑问 / ✎ 提问」 → 疑问本（localStorage） → 点「更新教材」
   ├─ HTML 无 __ECT_BRIDGE__（纯分享构建） → 状态行提示「当前是分享状态…」，不调模型、不导出 JSON、不弹权限窗
   ├─ HTML 有 __ECT_BRIDGE__ 但 /ping 连不上 → 弹窗 #permModal（给 startCmd 复制 + 本地网络权限提示 + 重试；并说明分享件不可更新）
   └─ 桥接在线：
        ├─ agentReady=false → 弹窗提示指定 --agent / --agent-cmd
        └─ POST /rewrite → 桥接在临时隔离副本调本机 agent CLI 改 nodes/*.html → 校验并三方合并允许范围内的改动回实时 src、记 revisions.json 并重建 → 轮询 /job：
             ├─ done → 页面 location.reload() 出绿色横幅（resolvedIds 内疑问显示已重讲，其余保持待重讲）
             └─ error（带 errorCode）→ 弹窗 #permModal 引导授权后点「重试」：
                  auth_required（未登录）/ permission_denied（沙箱或权限拦截）/ timeout / agent_missing
```

跨 agent 适配与权限设计（WorkBuddy/CodeBuddy 路径已实测；其余 CLI 参数经官方文档核对与模拟子进程测试，真机状态见 `cross-agent.md` §三）：
- **宿主识别**：`--agent` / `ECT_AGENT` 显式指定 > 宿主环境变量（WorkBuddy 的 `WORKBUDDY_*`/`CODEBUDDY_HOST` 先于 Claude Code 的 `CLAUDECODE`，避免 WorkBuddy 同时带 `CLAUDE_*` 时误判）> PATH 顺序 `codebuddy`/`cbc` → `claude` → `codex` → `gemini` → `kimi` → `opencode` → `cursor-agent`（独立 CLI 需在 PATH 上；不探测或拉起桌面客户端内置 CLI）（支持 PATH 上的 `codebuddy`/`cbc`）。
- **继承父会话沙箱与审批的环境**：桥接 `Popen` 传 `clean_child_env()`，该函数原样返回父进程环境变量副本，完整保留父会话的沙箱、审批、权限与 Hook 设置（包括 `SANDBOX_*`、`CODEX_SANDBOX`、审批规则和权限 Hook 变量），绝不剥离父会话的安全设置；子进程命令行也不携带任何自动批准参数，并在执行改写前已由用户确认改写范围。
- **后台启动方式（前提：用户已明确同意启动桥接）**：未征得用户明确同意前绝不启动桥接常驻进程。用户同意后，在 WorkBuddy 等有沙箱的环境，agent 必须用宿主的后台任务工具（`run_in_background`）启动桥接，不能用一次性脚本拉起后立即退出父进程制造孤儿进程（孤儿进程再拉起的子进程会被沙箱拒绝，exit 5）。
- **先征得用户同意再启用（第 8 步交付时询问，不默认自启）**：在读者本机生成教程时，先交付 `--strict` 通过的 HTML，并**主动向用户询问**是否开启网页在线「更新教材」（说明会启动监听 `127.0.0.1` 的本地桥接进程，并在用户点网页更新确认范围时调用本机 CLI）。**用户明确同意后**才运行 `tutor_bridge.py ... --preflight --probe-auth` 并用 `run_in_background` 启动桥接（显式带当前宿主的 `--agent`；桥接启动会自动重建出带 `__ECT_BRIDGE__` 的 HTML）。若预检返回 `auth_required`，当场给出 `loginCmd` 请用户在自己终端交互登录。若用户暂不开启，照常交付普通 HTML 并告知可直接在当前对话里贴疑问改写、或以后用 `startCmd` 启动；分享给他人的副本用 `build_tutorial.py --no-bridge`。
- **弹窗层级**：`#permModal` 等 `.modal` 的 `z-index` 为 260，高于疑问本 `.qn`（130）和 `.qn-scrim`（125）、toast（300 仅短暂浮层）；从疑问本里点「更新教材」触发 `auth_required` / `permission_denied` / 桥接离线时，授权弹窗一定显示在疑问本上层，不会被遮挡。
- **浏览器访问本地桥接**：桥接响应带 `Access-Control-Allow-Private-Network: true` 与 `Access-Control-Allow-Origin: *`，`file://`（Origin null）和本地 HTTP 预览页都能跨源访问 `127.0.0.1`。

## 2. 疑问记录与 `questions.json`

疑问本存在浏览器 `localStorage`，字段与导出格式一致：

```json
{
  "course": "数据结构",
  "exportedAt": "2026-12-23T12:30:00.000Z",
  "questions": [
    { "id": "q-abc123", "kp": "kp-1-2", "kpTitle": "1.2 时间复杂度",
      "path": "第 1 章 · 复杂度分析", "type": "符号/术语看不懂",
      "text": "O、Ω、Θ 到底有什么区别？", "at": "12-23 20:10", "status": "open" }
  ]
}
```

- 只处理 `status: "open"`；`resolved` 的跳过。
- 疑问类型是快捷标签（可空）：通用 6 个——`没看懂定义`、`缺前置知识`、`为什么这样做`、`例子没看懂`、`符号/术语看不懂`、`考试怎么考`；`humanities` / `mixed` 课程多 2 个——`背不住/记混了`、`不会答题/写不出来`。
- 自测做错写进疑问本的条目：`type: "自测做错"`，`text` 以「自测题做错：…」开头。

## 3. 页面内「更新教材」做了什么（通过本机桥接）

- 先检查 `window.__ECT_BRIDGE__`（含 url 与 token）是否存在 → 有 url/token 则带 token `GET /ping`（1.5s 超时）；连不上（非 403）弹 `#permModal` 给 `startCmd` 引导启动/授权，403 token 失效自动刷新同步新配置。若无 url/token，按构建标记区分：**`shareOnly:false`（本机普通构建、尚未开启过桥接）**弹 `#permModal`「本机在线更新尚未开启」给本地 `startCmd`（一键复制终端启动命令，或回对话让 agent 开启，启动后点「重新加载连接」）；**`shareOnly:true`（显式 `--no-bridge` 分享副本）**弹分享说明并附一键「复制我的疑问清单」。两类都不会自动启动后台服务或系统权限弹窗。
- 桥接连通后**先弹改写范围确认框**：前端按 `__ECT_TREE__` 与 `REWRITE_DEPTH` 算出每个提问 kp 及其向下 `rewriteDepth` 代的并集（去重、保持分组顺序），列出分组标题与节点标题清单、总节数；读者点「确认改写」才发 `POST /rewrite`，携带 `{questions: [...], confirmed: true, scopeIds: [...]}`（同时置 `updating` 防重复点击）；点「取消」直接关闭、不发请求。后端返回 `scope_confirm_required` / `scope_changed` 时弹「重新确认改写范围」引导重新核对。
- 桥接端（`tutor_bridge.py`）：
  - **范围确认门禁（先于一切子进程）**：`start_rewrite` 在解析 agent CLI、创建任务之前先校验 `payload.confirmed is True`（否则抛 `BridgeOpError(code="scope_confirm_required")` 返回 HTTP 400）；若带 `scopeIds` 则必须与后端按 `rewriteDepth` 重算的期望范围集合一致，否则返回 `scope_changed`。未确认请求绝不产生 job、绝不调起子进程；
  - 按 `kp` 分组；用 `subtree.py` 的树遍历取每组「提问节点 + 向下 `rewriteDepth`（默认 2）代」的范围与现有片段内容；同时自动把直接父节点、兄弟节点、前置节点作为**只读上下文节点**附在 prompt 末尾（仅供对齐术语，不放进 `allowed` 可改白名单）；
  - 写出完整 prompt 到实时 `<src>/.ect-rewrite/prompt.md` 并复制到临时副本（含三块结构规则、标签/class 白名单、`.q-opts` 写法、篇幅限制、**每条疑问的 id**、本轮计划升级的 `skim` 节点清单，以及 `.ect-rewrite/summary.json` 的 JSON 格式）；
  - 解析本机 agent 命令（`--agent-cmd`/`ECT_AGENT_CMD` → `--agent`/`ECT_AGENT` 显式 profile（支持 `codebuddy`/`claude`/`codex`/`gemini`/`kimi`/`opencode`/`cursor` 及 `--agent-profiles` JSON 自定义 profile）→ 宿主会话环境变量 → PATH 顺序探测；完整矩阵见 `cross-agent.md`），在**系统临时目录的隔离副本**（`cwd=<临时副本>`，内含 `nodes/`、`pages/`、`analysis/`、`outline.json`、`revisions.json`）下运行，默认超时 600 秒（`--agent-timeout` 可调）；默认 prompt 通过相对路径文件传递（短提示词让 agent 用文件读取工具读它），也支持 `{full_prompt}` 参数内联或 `prompt_via: "stdin"` 管道传入，避开 Windows 命令行长度限制。子进程在运行期间不直接写实时 `src/`；
  - 运行结束后在副本里做**提交前校验**（只检查 `allowed` 范围内被改动的节点）：片段非空、标签平衡、无 `script/style/h1-h3/a/button/img` 或 `on*=`、class 白名单、1–2 个 `.past-q` 与 `.quiz-item`、`details.quiz-a` + `.ans-key` 答案块齐全；**内容留存校验**逐节点比对改写前后每道真题的题干 `.pq-q`、来源 `.pq-src`、选项、`data-answer`/`data-multi`、**真题答案键**，以及每道自测的题号 `.qn`、题干、选项、自测答案键，题数不得增删（例外见下）。若确需按疑问替换某道题，须保持该题总数不变并在 `summary.json` 的 `replacedItems` 中列出 `"<节点id>:past#序号"` 或 `"<节点id>:quiz#序号"`，且在 `note` 说明原因。副本中范围外节点、`outline.json` 或 `pages/` 的改动**直接不提交**（不改实时文件）；
  - **mode 升级与自测题量衔接**：`groups_order` 里当前 `mode: "skim"` 的被问节点会进入 `planned_upgrades`。prompt 明确要求桥接把它升为 `standard`、正文不少于 200 字补到位（不设硬上限，图表不计字数）、自测达到 2–3 题；内容留存对此类升级节点**只允许在末尾追加新自测**（原有自测位置与内容不变）。提交时仅当该节点实际改写了 HTML、且实时 `outline.json` 里它的 `mode` 仍为 `skim` 时，桥接才在实时 `outline.json` 写入 `mode: "standard"` 并在 revisions `note` 注明 `mode→standard`（若外部已并发改成别的 mode 则尊重外部值）；
  - **三方合并与并发保护**：验收通过后，桥接在 `self.lock` 内重新读取实时文件，把每个改动节点的「副本基线 → 副本新稿」与实时内容做三方合并：不相交改动都保留（包括任务运行期间对话里对范围外节点、同一节点的其他段落、`outline.json` 其他字段的修改）；若同一处重叠修改不同，返回 `content_conflict` 中止提交，实时内容保持外部版本。随后临时写入本次结果跑增量构建警告门禁（禁止引入新警告）与 `build_tutorial.py`；任一步失败只撤销「仍是桥接刚写入字节」的文件，绝不覆盖外部后续写入。副本任务结束（含超时、报错）后删除；超时先杀进程树；
  - 更新 `revisions.json`：读取提交时的实时 `revisions.json`，只对**实际改动节点**写同一个批次 `rev = max(全树当前最大 rev, 调用方传入 rev 或 0) + 1`（在线桥接传 0，即全树最大 `rev + 1`）；`resolved` **只追加 `summary.json` 中 `resolvedIds` 与本次提交疑问 id 的交集**——漏写、非数组、包含别的 id 都不会多勾。`resolvedIds` 为空的疑问保留待重讲。桥接把消费的 summary 归档到实时 `<src>/.ect-rewrite/summary.json` 便于排查。在线桥接**不改** `analysis/learner-profile.md`、`analysis/changelog.md` 与 `dropped` 放弃清单。
- 页面每 2 秒 `GET /job?id=...` 轮询：显示「本机 agent 正在重写（已用时 N 秒）」→ `done` 后自动 `location.reload()`，页面从磁盘读出重建后的 HTML，改动节点顶部出现绿色横幅「已按你的疑问重讲 · 维度 · 第 N 版：note」；`resolvedIds` 中的疑问显示「已重讲」，未列入的仍为「待重讲」，job 返回里带 `resolvedCount / questionCount / resolvedIds / modeUpgrades`；`error` 时既在疑问本底部 `.qn-status` 显示原因，也按 `errorCode` 弹出 `#permModal`（`auth_required` 附一键复制 `loginCmd` 与 `/login` 登录步骤；`permission_denied` 列需授权项与 `startCmd`；`agent_missing` 提示指定 `--agent`；`content_conflict`/`timeout`/其他给「重试更新」），实时源文件保持外部版本。

## 4. 范围与维度

**范围**：可改范围 `in_scope` = 提问节点（第 0 代）+ 向下最多 `rewriteDepth` 代（默认 2：子、孙）。第 3 代起默认已掌握、不改；用户直接对深层节点提问，则它成为第 0 代；多个问题取子树并集。**关联上下文 `context`** = 父链、兄弟与 `prereq` 前置节点：仅供阅读对齐术语口径与避免重复定义，**默认不在可改范围内**（若疑问根子在父级概念，直接对父级节点也提问，父级进入第 0 代范围即可连带其子树）。汇报里写明「第 3 代后 N 个节点默认已掌握，未改写」。

**维度**（同类共病一起改，不单独解释这一句）：

| 疑问类型 | 维度 | 子树内动作 |
|---|---|---|
| 符号/术语看不懂 | 符号记号 | 加符号说明；同类符号首次出现处补解释；术语统一 |
| 没看懂定义 | 定义术语 | 在对应 `.term` 的 `.quote/.sym/.plain` 与「概念联系」里把定义讲清（教材原话不改写，通俗与反例放 `.plain` / 概念联系）；子节点引用处同步 |
| 缺前置知识 | 前置知识 | 把必需前置解释并入对应名词 `.plain`、「概念联系」或「必记」条目；依赖推导补中间步骤，不打乱四段式、不在节点前加独立补丁段 |
| 为什么这样做 / 推导卡住 | 推导过程 | 重写推导；同风格推导统一「多一步过渡 + 说人话」 |
| 例子没看懂 | 例子类比 | 换 / 拆例子、类比；同背景的全部换掉 |
| 考试怎么考 | 考法题型 | 补考法 / 答题模板 / 采分点；对应考点同步 |
| 背不住、记混了 | 记忆口诀 | 补口诀 / 对比表 / 首字缩记；加易混对比 |
| 不会答题、写不出来 | 答题模板 | 补分点答题模板；同类题统一 |
| 自测做错 | 综合理解 | 按错因归入以上某类 |

## 5. 离线重写流程（对话内 / 固化到磁盘）

1. **读 `questions.json`**（附件或粘贴），只取 `status: "open"`。
2. **合并**同子树问题（同一 `kp` 或祖先关系）；祖先优先：祖先的问题会连带重写后代，后代不重复处理。
3. **取范围**：

   ```bash
   python scripts/subtree.py --src <src> --kp <id> --depth 2
   ```

   返回 `in_scope`（含 `id/title/file/gen/mode/rev`）、`skipped`（超出代际的节点）与 `context`（父/兄弟/前置关联节点，标注 `relation`；若树是叶节点平铺则 `in_scope` 常只有 1 个节点，此时建议向用户说明并用第 6 步分层规则重建树，或同时选关联节点提问）。`--with-html` 可一并带出 `in_scope` 与 `context` 各节点当前正文；`--find <文字>` 查 id；`--tree` 看全树。
4. **备份**：把范围内每个节点的现有片段复制到 `src/.history/<kp>/v<新版本号>/`（只作本地备份，不要提交到仓库）。
5. **重写**（按 §6 与 §7）：
   - 被问节点在**知识点四段式框架内**直接正面回答读者疑问（可自然引用原话），**不要另起「先从你的疑问说起」桥接段**；
   - 按维度改写范围内需要调整的节点，输出完整三块正文（知识点按 §7 与 `writing-guide.md` §一 的四段式写）；只写实际修改过的节点文件；
   - 保留仍然正确的内容；
   - 离线对话重写的 `skim` 节点被问 → 可在 `outline.json` 升级为 `standard` 或 `deep`（按疑问复杂度选），同步把自测题量调到对应区间（原题内容留存或显式说明换题），并在 `revisions.json` 的 `note` 里注明。这与在线桥接固定升 `standard` 不同；
   - 第 3 代起不碰。
6. **更新记录**：`revisions.json` 只对实际改动节点写 `nodes[id] = {rev, dimension, note}`（批次 rev 规则见 §8）；`resolved` **只追加本次已真正回答解决的问题 id**，没答到的继续保留；`analysis/learner-profile.md`、`analysis/changelog.md` 记一笔（这步是离线流程动作，在线桥接不自动做）。
7. **重建**（覆盖同一路径）：

   ```bash
   python scripts/build_tutorial.py --src <src> --out <html>
   ```

   **普通重建始终用这条命令**：本地已有 `.ect-bridge.json` 时会自动保留桥接配置，正在运行的桥接服务也会继续用，不需要重启。**不要**为了「保持桥接在线」再执行一次 `tutor_bridge.py` 去顶替重建——那命令是启动一个新的常驻阻塞服务（会另挑端口并改写 token）。只有原本没启动桥接、且确实要新起在线更新服务时，才在独立后台任务里运行 `tutor_bridge.py`（同一 `src/out` 不要同时跑两个桥接）。
8. **汇报**：哪个节点 / 第几版 / 维度 / 改了什么 / 解决哪些问题 / 哪些代际跳过。

## 6. `subtree.py` 速查

```bash
python scripts/subtree.py --src <src> --kp kp-1-2              # 范围（默认深度读 outline.rewriteDepth）
python scripts/subtree.py --src <src> --kp kp-1-2 --depth 1    # 只看子代
python scripts/subtree.py --src <src> --kp kp-1-2 --with-html  # 带当前正文
python scripts/subtree.py --src <src> --find 时间复杂度         # 按 id / 标题找节点
python scripts/subtree.py --src <src> --tree                   # 打印整棵知识树
python scripts/subtree.py --src <src> --kp kp-1-2 --out scope.json
```

输出要点：`in_scope[]`（`gen=0` 是被问节点，`gen=1/2` 是后代；`mode`、`rev`、`file`）、`skipped[]`（超出代际，含原因）、`missing_files[]`、`warnings[]`（被问节点是 `skim` 会提示升级，并说明离线可升 `standard/deep`、在线桥接固定升 `standard`）。`--kp` 不存在时退出码 2 并给出 `candidates`。

## 7. 重写内容规则

- **写作与结构母本**：四段式、`.terms` 可省条件、`.plain` 易懂方法（一般例子 / 安全内联 SVG）、答案块格式、标签与 class 白名单、禁用项、来源 `.pq-src`、字数口径与预算，**一律以 `references/writing-guide.md` §一（以及 §五在线 agent 规则区）为唯一标准**，本文件不再另抄一份规则正文。桥接在线重写时发给子 agent 的规则就是 `sync_rules.py` 从母本 §五自动同步的 `AGENT_PROMPT_RULES`。
- **重写专属约束（在四段式框架内答疑问）**：
  - 读者疑问在四段式内正面回答，不另起「先从你的疑问说起」导语段，不打乱顺序，不加节点开头补丁段（前置衔接融入「概念联系」）。
  - **保留仍然正确的内容**；只改与疑问相关的表述，同类共病一起改；三块结构不能少（`.past-q` 1–2 道，`.quiz-item` 按 `mode` 题量）。
  - 原有真题/自测题干、来源、选项、答案键受内容留存保护；离线换题须在 `note` 说明，在线换题须在 `replacedItems` 声明。`.terms` 零新名词时可省略，改写后若引入了新的首次名词需按母本补 `.term` 并避免与前序节点重复。
  - 不编造年份、题号、页码；来源沿用或改写为真实真题年份（无年份不写年份）或不含年份的 `仿写 · 题型`。
- **改完自检**：离线手动改完片段后运行 `python scripts/build_tutorial.py --src <src> --out <html>`（安全/结构硬错误会直接退出码 1），修到只剩必要提示后再跑 `--strict` 确认 0 警告；正在运行的本地桥接会自动保留，无需重启。在线桥接在提交前自动做片段校验、留存校验与**增量警告门禁**（比基线多出任何警告，如字数超区间、题量不符、四段式顺序错，整批不写入实时 `src/`）。

## 8. `revisions.json` 格式与更新

```json
{
  "resolved": ["q-abc123"],
  "nodes": {
    "kp-1-2":   { "rev": 3, "dimension": "推导过程", "note": "补常数项为何可删的数值例子" },
    "kp-1-2-1": { "rev": 3, "dimension": "推导过程", "note": "补常数项为何可删的数值例子" }
  },
  "scopes": []
}
```

- **只给本次实际改动的节点写同一个批次 `rev`**，统一取 `max(全树 revisions.json 当前最大 rev, 调用方传入 rev 或 0) + 1`：在线桥接传 0（即全树最大 `rev + 1`）；`/apply` 用请求体 `rev` 作传入值；离线对话重写没有页面传值时按 0 计。未改动的范围内节点不升 `rev`、不加横幅。
- `dimension` ≤20 字，`note` ≤60 字，写清「改了什么」，不要写空话。
- 构建时 `revisions.json` 里有的节点会自动加绿色横幅并清空该节点自测标记（保留「看完 / 理解了」）。

## 9. 兜底

- **缺 `id`**：用 `kp + text` 生成临时 id（如 `q-tmp-1`）。
- **`kp` 不存在**：先 `--find` 标题关键字；找最近祖先节点或同名节点重写；仍找不到 → 在汇报里说明哪条没处理，不要硬改别的节点。
- **跨子树**：分别按各自的 `kp` 走流程，不要合并成一个范围。
- **一次 > 6 条未解决疑问**：先合并同子树，或分两批处理；每批汇报。
- **节点没有 `file`**：`outline.json` 里补 `file` 再重写。
- **片段标签不平衡**：按 `build_tutorial.py` 的警告修（多为漏 `</div>`）。

## 10. 汇报模板

> 已按疑问重写「1.2 时间复杂度」（第 3 版，维度：推导过程）：开头正面解释「3n 为什么能写成 O(n)」，补了 n=10/100/1000 的数值对比，同步改了子节点 1.2.1、1.2.1.1、1.2.2 的措辞；解决了 2 条疑问（q-abc123、q-def456）；范围外无第 3 代节点。已重建 `数据结构-期末速成教程.html`。

## 11. 边界

- 页面内「更新教材」只在**桥接在线**时可用，且会直接写回磁盘 `src/nodes/*.html`、更新 `revisions.json` 并重建 HTML（刷新、重开、分享都是新版）。
- 纯分享构建（无 `__ECT_BRIDGE__`）提示分享状态不可更新；需要更新请把疑问复制回对话交给有 `src/` 的 agent 走 §5 离线流程。
- 有 bridge 配置但桥接未启动时，页面弹窗引导启动/授权；沙箱禁止读取 agent 登录凭据时，桥接应在用户自己的系统终端里运行（弹窗的 `startCmd` 一键复制即可）。

## 12. 生成时预检、登录命令与弹窗排障细则

> 本节承接 `SKILL.md`「更新教材」小节的完整执行细则；平时按 SKILL.md 简表执行，遇到登录、权限或弹窗异常再查本节。

### 12.1 预检、常驻启动与在线改写细则（须用户先明确同意开启桥接）
1. **征得同意后当场跑预检**：仅在用户明确同意开启网页在线「更新教材」后，才运行 `python scripts/tutor_bridge.py --src <src> --out <html> [--agent <宿主>] --preflight --probe-auth`；用户未同意时不自动执行预检或拉起子进程。若预检（探测端口、在临时目录拉起本机 agent CLI 子进程）被沙箱/权限策略拦截，**当场走宿主 agent 的原生权限申请向用户请求授权**（如 WorkBuddy 申请非沙箱执行权限、Claude Code/Codex 触发命令批准弹窗请用户点允许）。
2. **同意后启动常驻桥接**：预检若 `alreadyRunning: true` 且与本次同一份 `src`/最新脚本，可复用现有桥接；否则用**宿主 agent 的后台任务机制**（如 `run_in_background`）启动 `tutor_bridge.py`（带 `--agent` 指定当前宿主）。启动时若弹出权限确认（允许后台运行、允许监听 127.0.0.1 端口、允许访问工作区文件），当场请用户点「允许」。**不要**用一次性脚本 `Popen` 后让父进程立即退出制造孤儿桥接进程（在带沙箱的宿主里孤儿进程拉起的子 agent 会被拒执行，典型 exit 5、空日志）。若用户拒绝权限或命中硬黑名单（不可绕过），当场告诉用户原因，照常交付教程并把 `startCmd` 给用户备用（以后由用户自己决定是否运行）。
3. **按预检 JSON 当场处理授权/登录，并在交付说明里写清**：
     - `probeStatus == "ok"`：本机 agent 可直接调用，交付时告知「已接入本机 <agentLabel>，教材可直接更新」。
     - `probeStatus == "auth_required"`：**生成教程时就把登录授权需求提给用户**——告诉用户桥接已就绪，但本机 agent 命令行还需登录一次（附可复制的 `loginCmd`），请用户在自己电脑的系统终端里运行 `loginCmd` 并按提示交互登录；用户完成后重跑 `--preflight --probe-auth` 确认 `ok` 再交付。若用户选择稍后登录，明确提醒「首次在疑问本点『更新教材』会弹出登录授权窗引导你登录」。各 CLI 登录均在用户终端交互完成（如 `codex login`、`opencode auth login`、`cursor-agent login` 直接执行，独立 `codebuddy`、`claude`、`gemini` 运行 `loginCmd` 后按交互提示登录或输入 `/login`、`/auth`），桥接不代替用户写凭据文件。详见 `references/cross-agent.md` §三。
     - `probeStatus == "permission_denied"`：当场向用户说明需要的权限（运行本机 agent 程序、修改 `src/nodes`、读取登录配置）并请求授权重试；若在宿主沙箱会话里无法授予子进程权限，请用户在系统终端运行 `startCmd` 启动桥接。
     - `agentReady == false`：当场告知未找到 agent CLI，询问用户要装哪个或指定 `--agent` / `--agent-cmd`。
     - `probeStatus == "timeout"` / `"unknown"`：不强行卡住交付，但告知用户「自动登录探针未确认，首次更新若失败页面会弹窗引导授权」，并确保 HTML 已带 `__ECT_BRIDGE__` 且 `/ping` 返回 `ok:true`。
  4. **桥接与分享副本说明**：交付前**用 `AskUserQuestion` 等结构化提问工具主动问一次**是否开启在线桥接（不只在长文末顺带提一句，也不得默默跳过不问）。用户未同意或暂未答时直接交付普通本地 HTML（带 `shareOnly:false` 与本机 `startCmd` 标记，不含 url/token）：读者在网页里点「更新教材」会看到开启引导弹窗，在对话里贴疑问也能走 §5 离线进化。要发给别人时必须用 `python scripts/build_tutorial.py --src <src> --out <分享版.html> --no-bridge` 出一份带 `shareOnly:true`、不含 token/本地路径的干净副本。
- **桥接在线**：点「更新教材」→ 弹范围确认框列明拟改写节点并获读者确认 → 带 `confirmed:true` 与 `scopeIds` 发 `POST /rewrite` → 按 `kp` 分组取「该节点 + 向下 `rewriteDepth`（默认 2）代」生成 prompt（内嵌疑问 id 与本轮需升级的 `skim` 节点清单）→ 调本机 agent CLI 在**系统临时目录的隔离副本**（`cwd=<临时副本>`）里改 `nodes/*.html`、写 `.ect-rewrite/summary.json` → 桥接验收（片段安全/结构、**内容留存校验**：既有真题/自测题干、来源、选项、`data-answer`、题号、答案键不得静默改动，确需换题须在 `replacedItems` 声明；升级节点只允许末尾追加自测凑足 2–3 题；增量构建警告门禁）→ 在锁内把**允许范围内实际改动的节点**三方合并回实时 `src/`（保留并发外部修改；同段冲突报 `content_conflict` 并中止，不覆盖对方内容）→ 只把 `summary.resolvedIds` 中本批提交过的疑问 id 加入 `resolved`（漏写/非法值按 `[]`，未解决疑问保持待重讲），被问且改写的 `skim` 节点 `mode` 由桥接写为 `standard`（若实时值仍是 `skim`）→ 更新 `revisions.json`（只对改动节点写全树统一批次 `rev`）并重建 HTML → 页面自动刷新。在线桥接不改 `analysis/learner-profile.md` 正文与 `dropped` 放弃清单。

### 12.2 页面弹窗（`#permModal`）与状态保留细则
- **需要用户提供权限 / 操作时 → 页面弹窗（`#permModal`）提示**（弹窗 `z-index:260`，高于疑问本抽屉 `130` 与遮罩 `125`，在疑问本内点「更新教材」时弹窗一定显示在最上层）：
  - **本机桥接状态保留**：`tutor_bridge.py` 启动时会把 `url`/`token`/`startCmd`/`loginCmd` 写入 `<src>/.ect-bridge.json`（已在 `.gitignore` 排除）。此后在本地用普通 `build_tutorial.py` 重建该 `src` 会**自动保留桥接配置**，不会冲掉变回分享态；要打包发给别人或上传 GitHub 时，必须加 `--no-bridge` 生成干净构建（或直接把纯 `build_tutorial.py` 产物拷走）。
- **未开启桥接的本机教程 vs 纯分享副本**：两者都不在加载页面时自动弹窗或自启服务；当读者主动点「更新教材」且疑问本有待重讲疑问时——本机未开启（`shareOnly:false`）弹「本机在线更新尚未开启」给开启说明、终端 `startCmd` 一键复制与「重新加载连接」；纯分享副本（`shareOnly:true`）弹「分享副本不能在这台电脑更新源文件」并提供一键复制疑问清单。
  - **有 bridge 配置但连不上桥接**：弹窗「需要启动本机桥接（或授权本地网络访问）」——给出终端启动命令（一键复制）+「我已启动/已授权，继续更新」重试按钮；同时说明若是别人分享的 HTML 即为分享状态不可更新。若桥接已重启导致旧 token 403，页面自动刷新加载新 token。
  - **`agent_missing`**：弹窗提示未找到本机 agent CLI，指导加 `--agent` 或 `--agent-cmd` 重启桥接。
  - **`auth_required`**（未登录 / 401 / 登录过期）：弹窗提示请用户先在本机系统终端运行该 agent 的 `loginCmd`（可一键复制）进入交互界面登录，完成后点「我已完成登录，重试更新」。桥接不代替用户执行 OAuth 写 token、也不生成或读取工作区凭据文件。如果用户使用的是 WorkBuddy 桌面版或未单独安装交互版 CLI，建议直接在宿主当前对话内按疑问做对话改写（每次修改由宿主原生权限弹窗向用户确认）。
  - **`permission_denied`**（EPERM / 沙箱或审批拦截）：桥接保留父会话沙箱与审批设置、不传自动批准参数，因此非交互子进程若遇到需要人工审批的写入会被拒绝。此时弹窗提示用户：可直接在当前宿主对话里把疑问发给 agent，由宿主 agent 展示修改范围并逐次走原生权限确认弹窗征得用户同意后修改；或在用户自己的交互终端里运行 `startCmd` / 对应 CLI 并在弹出的授权提示中点「允许」。附日志路径（`src/.ect-rewrite/agent.log`）供排查，绝不建议用户开启绕过权限的参数。

