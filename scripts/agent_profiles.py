#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-agent profile registry for exam-cram-tutor (stdlib only, shared by bridge & installer).

Each bridge profile describes how to run ONE local coding-agent CLI non-interactively
inside an isolated staging copy of src/:
- bins: executable names to resolve on PATH (bin_path in custom JSON can override with an absolute path)
- args: arguments AFTER the executable; placeholders:
    {prompt}       -> short prompt instructing the agent to read .ect-rewrite/prompt.md (default for built-ins)
    {prompt_file}  -> relative path of the full task prompt (.ect-rewrite/prompt.md)
    {full_prompt}  -> entire task prompt text inline (not recommended on Windows for long prompts)
    {stdin}        -> remove token and deliver the full prompt text via process stdin
  If no prompt placeholder is given and prompt_via != "stdin", {prompt} (short prompt) is appended.
- login_tail: arguments appended after the executable for `login_command_for`.
- supports_probe: whether --preflight --probe-auth may run a tiny read-only probe with this profile.
- bridge_child: False marks a profile that is installable/host-detectable only, never spawned as a bridge child.

Safety policy:
- Bridge profiles NEVER pass auto-approval / permission-bypass flags. They run with each CLI's default
  permission and approval behavior and inherit the parent process's sandbox and approval environment.
- Custom --agent-cmd and custom profiles JSON are also checked by auto_approval_violation() and rejected
  if they contain auto-approval flags.
- Kimi Code's print mode (-p) always auto-approves regular file writes per official docs and cannot be
  combined with manual-approval flags, so `kimi` has bridge_child=False: Kimi users run this skill natively
  inside the interactive Kimi session, where the host asks the user before edits.
"""
import copy
import json
import os
from pathlib import Path

WORK_REL_PROMPT = ".ect-rewrite/prompt.md"

BUILTIN_PROFILES = {
    "codebuddy": {
        "label": "CodeBuddy（本机命令行）",
        "aliases": ["workbuddy", "wb", "cbc"],
        "bins": ["codebuddy", "cbc"],
        "args": ["-p", "--no-session-persistence", "{prompt}"],
        "login_tail": [],
        "supports_probe": True,
        "host_env": ["WORKBUDDY_PRODUCT_NAME", "WORKBUDDY_APP_NAME", "CODEBUDDY_HOST"],
        "context_file": "AGENTS.md",
    },
    "claude": {
        "label": "Claude Code",
        "aliases": ["claude-code"],
        "bins": ["claude"],
        "args": ["-p", "{prompt}"],
        "login_tail": [],
        "supports_probe": True,
        "host_env": ["CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT"],
        "user_skill_dir": "~/.claude/skills",
        "project_skill_dir": ".claude/skills",
        "context_file": "CLAUDE.md",
    },
    "codex": {
        "label": "OpenAI Codex",
        "aliases": ["codex-cli"],
        "bins": ["codex"],
        "args": ["exec", "--skip-git-repo-check", "{prompt}"],
        "login_tail": ["login"],
        "supports_probe": True,
        "host_env": ["CODEX_THREAD_ID", "CODEX_SANDBOX", "CODEX_HOME"],
        "user_skill_dir": "~/.codex/skills",
        "project_skill_dir": ".agents/skills",
        "context_file": "AGENTS.md",
    },
    "gemini": {
        "label": "Gemini CLI",
        "aliases": ["gemini-cli"],
        "bins": ["gemini"],
        "args": ["-p", "{prompt}"],
        "login_tail": [],
        "supports_probe": True,
        "host_env": [],
        "user_skill_dir": "~/.gemini/skills",
        "project_skill_dir": ".gemini/skills",
        "context_file": "GEMINI.md",
    },
    "kimi": {
        "label": "Kimi Code CLI（仅原生交互会话安装，不走无头桥接）",
        "aliases": ["kimi-code", "kimicode"],
        "bins": ["kimi"],
        "bridge_child": False,
        "args": [],
        "login_tail": ["login"],
        "supports_probe": False,
        "host_env": ["KIMI_CODE_SESSION_ID"],
        "user_skill_dir": "~/.kimi-code/skills",
        "project_skill_dir": ".kimi-code/skills",
        "context_file": "AGENTS.md",
    },
    "opencode": {
        "label": "OpenCode",
        "aliases": ["open-code", "open_code"],
        "bins": ["opencode"],
        "args": ["run", "{prompt}"],
        "login_tail": ["auth", "login"],
        "supports_probe": True,
        "host_env": [],
        "user_skill_dir": "~/.config/opencode/skills",
        "project_skill_dir": ".opencode/skills",
        "context_file": "AGENTS.md",
    },
    "cursor": {
        "label": "Cursor Agent CLI",
        "aliases": ["cursor-agent"],
        "bins": ["cursor-agent"],
        "explicit_extra_bins": ["agent"],
        "args": ["-p", "--output-format", "text", "{prompt}"],
        "login_tail": ["login"],
        "supports_probe": True,
        "host_env": [],
        "user_skill_dir": "~/.cursor/skills",
        "project_skill_dir": ".cursor/skills",
        "context_file": "AGENTS.md",
    },
}

# Order used for blind PATH auto-detection when host env gives no hint.
# Only profiles with bridge_child=True and user_skill_dir are bridgeable.
DEFAULT_AUTO_ORDER = ["codebuddy", "claude", "codex", "gemini", "opencode", "cursor"]

# Skill installation targets: profile keys with verified skill directories + WorkBuddy & cross-agent standard dir.
EXTRA_INSTALL_TARGETS = {
    "workbuddy": {
        "label": "WorkBuddy",
        "user_skill_dir": "~/.workbuddy/skills",
        "project_skill_dir": ".workbuddy/skills",
        "context_file": "AGENTS.md",
    },
    "shared-agents": {
        "label": "通用 ~/.agents/skills（Codex / Gemini / Kimi / OpenCode / Cursor 均可读）",
        "user_skill_dir": "~/.agents/skills",
        "project_skill_dir": ".agents/skills",
        "context_file": "AGENTS.md",
    },
}


def default_user_profiles_path():
    return Path.home() / ".exam-cram-tutor" / "agents.json"


# Flags/modes that auto-approve file edits or bypass sandbox/approval prompts.
AUTO_APPROVE_TOKENS = (
    "--yolo", "-y", "--yes", "--auto", "--afk", "--auto-approve", "--auto-edit",
    "--accept-edits", "--force", "--full-auto", "--dangerously-skip-permissions",
    "--dangerously-bypass-approvals-and-sandbox", "--skip-trust",
)
AUTO_APPROVE_VALUES = (
    "acceptedits", "bypasspermissions", "dontask", "workspace-write",
    "danger-full-access", "auto_edit", "yolo",
)
NO_ASK_APPROVAL_FLAGS = ("--ask-for-approval", "--approval-policy")


def auto_approval_violation(argv):
    """Return a human-readable reason if argv contains auto-approval flags, else ""."""
    tokens = [str(t).strip().lower() for t in (argv or [])]
    for i, t in enumerate(tokens):
        if t in AUTO_APPROVE_TOKENS:
            return "argument %r auto-approves actions or bypasses approvals" % t
        for prefix in ("--permission-mode=", "--approval-mode=", "--sandbox=", "--ask-for-approval=", "--approval-policy="):
            if t.startswith(prefix) and t[len(prefix):] in AUTO_APPROVE_VALUES + ("never",):
                return "argument %r sets an auto-approval or permissive sandbox mode" % t
        if t in ("--permission-mode", "--approval-mode", "--sandbox") and i + 1 < len(tokens):
            if tokens[i + 1] in AUTO_APPROVE_VALUES:
                return "flag %s with value %r bypasses manual approvals" % (t, tokens[i + 1])
        if t in NO_ASK_APPROVAL_FLAGS and i + 1 < len(tokens) and tokens[i + 1] == "never":
            return "flag %s never disables approval prompts" % t
        if t in ("--allowedtools", "--allowed-tools", "--allowed_tools") and i + 1 < len(tokens):
            tools = tokens[i + 1].lower()
            if any(w in tools for w in ("edit", "write", "bash")):
                return "flag %s pre-authorizes write/shell tools (%s)" % (t, tokens[i + 1])
    return ""


def _validate_profile(name, p):
    if not isinstance(p, dict):
        raise ValueError("agent profile %r must be an object" % name)
    if "argv" in p:
        # Convenience full-argv form: ["bin", "flag1", "{prompt}"] -> bins + args
        av = p["argv"]
        if not isinstance(av, list) or not av or not all(isinstance(x, str) for x in av):
            raise ValueError("agent profile %r argv must be a non-empty string list" % name)
        p = dict(p)
        p.pop("argv")
        p["bins"] = p.get("bins") or [av[0]]
        p["args"] = av[1:]
    for k in ("bins", "args", "login_tail", "host_env", "aliases", "explicit_extra_bins"):
        if k in p and p[k] is not None:
            v = p[k]
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise ValueError("agent profile %r field %s must be a string list" % (name, k))
    if p.get("bridge_child") is False:
        return p
    if "args" not in p or not p["args"]:
        raise ValueError("agent profile %r requires a non-empty args list" % name)
    if not p.get("bins") and not p.get("bin_path"):
        raise ValueError("agent profile %r requires bins or bin_path" % name)
    bad = auto_approval_violation(p.get("args") or [])
    if bad:
        raise ValueError("agent profile %r rejected for safety: %s (keep default approval settings)" % (name, bad))
    return p


def load_profiles(profiles_file=None, environ=None):
    """Return merged BUILTIN_PROFILES + external JSON overrides/additions.

    Lookup order for external JSON: explicit profiles_file > env ECT_AGENT_PROFILES >
    ~/.exam-cram-tutor/agents.json (if it exists). Explicit/env-specified paths must exist and be valid.
    """
    env = environ if environ is not None else os.environ
    profiles = copy.deepcopy(BUILTIN_PROFILES)
    if profiles_file is not None and str(profiles_file).strip():
        explicit = str(profiles_file).strip()
    else:
        explicit = str(env.get("ECT_AGENT_PROFILES") or "").strip()
    path = Path(explicit).expanduser() if explicit else default_user_profiles_path()
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            raise ValueError("agent profiles JSON invalid (%s): %s" % (path, e))
        if not isinstance(data, dict):
            raise ValueError("agent profiles JSON root must be an object: %s" % path)
        if isinstance(data.get("profiles"), dict):
            data = data["profiles"]
        for key, val in data.items():
            name = str(key).strip().lower()
            if not name:
                continue
            base = copy.deepcopy(profiles.get(name, {}))
            merged = dict(base)
            merged.update(val or {})
            merged = _validate_profile(name, merged)
            profiles[name] = merged
    elif explicit:
        raise ValueError("agent profiles JSON not found: %s" % path)
    return profiles


def canonical_kind(name, profiles=None):
    s = (name or "").strip().lower()
    if not s:
        return ""
    profiles = profiles or BUILTIN_PROFILES
    if s in profiles:
        return s
    for k, p in profiles.items():
        for al in p.get("aliases") or []:
            if s == str(al).strip().lower():
                return k
    return s


def profile_label(mode, profiles=None):
    profiles = profiles or BUILTIN_PROFILES
    if mode in profiles:
        return str(profiles[mode].get("label") or mode)
    if mode == "cbc":
        return "CodeBuddy（cbc 命令）"
    if mode == "custom":
        return "自定义 agent 命令（--agent-cmd）"
    return mode or ""


def detect_host_kind(profiles=None, environ=None):
    env = environ if environ is not None else os.environ
    profiles = profiles or BUILTIN_PROFILES
    # Priority order avoids false-positive config vars (e.g. CODEX_HOME exported globally
    # while the actual host session is WorkBuddy or Claude Code).
    for key in ("codebuddy", "claude", "codex", "gemini", "kimi", "opencode", "cursor"):
        p = profiles.get(key) or {}
        for e in p.get("host_env") or []:
            if env.get(e):
                return key
    return ""


def install_targets():
    """Return mapping target_name -> {label, user_skill_dir, project_skill_dir, context_file}."""
    out = {}
    for k, p in BUILTIN_PROFILES.items():
        if p.get("user_skill_dir") and p.get("project_skill_dir"):
            out[k] = {f: p.get(f) for f in ("user_skill_dir", "project_skill_dir", "context_file")}
            out[k]["label"] = p.get("label") or k
    for k, v in EXTRA_INSTALL_TARGETS.items():
        out[k] = dict(v)
    return out


def resolve_user_skill_base(target, environ=None, home=None):
    """Resolve user-level skills root directory for a target (handles KIMI_CODE_HOME)."""
    env = environ if environ is not None else os.environ
    home = Path(home).expanduser() if home is not None else Path.home()
    tmap = install_targets()
    if target not in tmap:
        raise KeyError("unknown install target: %s" % target)
    raw = tmap[target]["user_skill_dir"]
    if target == "kimi" and env.get("KIMI_CODE_HOME"):
        return Path(env["KIMI_CODE_HOME"]).expanduser() / "skills"
    if raw.startswith("~/"):
        return home / raw[2:]
    return Path(raw).expanduser()


def skill_name_from_frontmatter(skill_dir):
    """Read `name:` from SKILL.md YAML frontmatter (minimal parser; falls back to dir name)."""
    skill_dir = Path(skill_dir)
    md = skill_dir / "SKILL.md"
    name = skill_dir.name
    try:
        txt = md.read_text(encoding="utf-8")
        if txt.startswith("---"):
            end = txt.find("\n---", 3)
            block = txt[3:end] if end != -1 else ""
            for line in block.splitlines():
                if line.startswith("name:"):
                    val = line.split(":", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    except Exception:
        pass
    return name
