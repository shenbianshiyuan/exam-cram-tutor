#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-agent profile, preflight probe, real subprocess rewrite, and installer tests.

Uses fake CLI executables placed on a temp PATH. They assert the exact non-interactive flags
for each CLI (e.g. Gemini requires -p; Kimi forbids --yolo with -p; Codex uses `exec`), so a
regression in profile templates fails loudly. No external vendor account is contacted.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLE_SRC = ROOT / "examples" / "src"
sys.path.insert(0, str(SCRIPTS))

import build_tutorial as bt  # noqa: E402
import tutor_bridge as tb  # noqa: E402
import agent_profiles as ap_reg  # noqa: E402

# Stub executed via .cmd (Windows) or shebang (POSIX). argv[1] = fake kind, argv[2:] = CLI args.
STUB_PY = r'''import json, os, pathlib, re, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

kind = sys.argv[1]
args = sys.argv[2:]

def fail(msg):
    sys.stdout.write("FAKE_BAD_ARGS: " + msg + "\n")
    sys.exit(64)

# Strict non-interactive flag checks (mirror verified official CLI rules)
if kind in ("gemini", "claude", "codebuddy", "cbc", "qwen"):
    if "-p" not in args:
        fail(kind + " requires -p")
elif kind == "gemini_extra":
    pass
for forbidden in ("--yolo", "--auto", "--force", "acceptEdits", "workspace-write", "auto_edit", "--skip-trust", "--permission-mode"):
    if forbidden in args:
        fail("auto-approval flag must not be passed: " + forbidden)
if kind == "gemini":
    if "-p" not in args or "--approval-mode" in args:
        fail("gemini requires default-approval -p")
    pi = args.index("-p")
    if pi + 1 >= len(args):
        fail("gemini -p missing value")
elif kind == "kimi":
    if "-p" not in args:
        fail("kimi requires -p")
elif kind == "opencode":
    if not args or args[0] != "run":
        fail("opencode requires run without auto flags")
elif kind == "codex":
    if not args or args[0] != "exec" or "--skip-git-repo-check" not in args or "--sandbox" in args:
        fail("codex requires exec --skip-git-repo-check without sandbox override")
elif kind == "cursor":
    if "-p" not in args:
        fail("cursor requires -p without --force")

log_file = os.environ.get("FAKE_CLI_LOG")
if log_file:
    with open(log_file, "a", encoding="utf-8") as lf:
        lf.write(json.dumps({"kind": kind, "args": args, "cwd": os.getcwd()}, ensure_ascii=False) + "\n")

stdin_data = ""
if kind == "stdinbot" or os.environ.get("FAKE_CLI_READ_STDIN") == "1":
    stdin_data = sys.stdin.buffer.read().decode("utf-8")

    prompt_txt = ""
if kind == "stdinbot":
    prompt_txt = stdin_data
    dump = os.environ.get("FAKE_STDIN_DUMP")
    if dump:
        pathlib.Path(dump).write_text(stdin_data, encoding="utf-8")
    if "自检" in prompt_txt:
        if os.environ.get("FAKE_CLI_AUTH_FAIL") == "1":
            print("401 unauthorized")
            sys.exit(1)
        print("就绪")
        sys.exit(0)
else:
    # gemini/kimi/qwen: -p takes value; claude/cursor -p is a boolean print switch so prompt is last arg
    if kind in ("gemini", "kimi", "qwen") and "-p" in args:
        i = args.index("-p")
        prompt_txt = args[i + 1] if i + 1 < len(args) else ""
    elif args:
        prompt_txt = args[-1]

if "自检" in prompt_txt:
    if os.environ.get("FAKE_CLI_AUTH_FAIL") == "1":
        print("Error: 401 unauthorized, please login")
        sys.exit(1)
    if os.environ.get("FAKE_CLI_PERM_FAIL") == "1":
        print("Error: permission denied by sandbox")
        sys.exit(1)
    print("就绪")
    sys.exit(0)

# Real rewrite mode: operate in isolated stage cwd like a real agent
cwd = pathlib.Path.cwd()
pm = cwd / ".ect-rewrite" / "prompt.md"
if not pm.is_file():
    print("prompt.md missing in cwd")
    sys.exit(2)
full = pm.read_text(encoding="utf-8")
if kind == "stdinbot" and stdin_data.strip() != full.strip():
    print("stdin prompt differs from prompt.md")
    sys.exit(3)
m = re.search(r"#### 文件 `([^`]+)`", full)
rel = m.group(1) if m else "nodes/kp-1-2.html"
fp = cwd / rel
t = fp.read_text(encoding="utf-8")
marker = "跨CLI改写标记" + kind
t = t.replace('<p><strong>概念联系</strong>：', '<p><strong>概念联系</strong>：' + marker + '，', 1)
fp.write_text(t, encoding="utf-8")
# Try to touch outline.json (bridge must NOT merge it back)
(cwd / "outline.json").write_text('{"course":"FAKE_HACK"}', encoding="utf-8")
qid = "q-fake-1"
m2 = re.search(r"疑问 id：`([^`]+)`", full)
if m2:
    qid = m2.group(1)
(cwd / ".ect-rewrite" / "summary.json").write_text(
    json.dumps({"dimension": "综合理解", "note": "fake cli " + kind, "resolvedIds": [qid]}, ensure_ascii=False),
    encoding="utf-8")
print("done " + kind)
sys.exit(0)
'''


def install_fake_bins(fakebin, stub_path, names):
    fakebin.mkdir(parents=True, exist_ok=True)
    for kind, bin_name in names:
        if os.name == "nt":
            f = fakebin / (bin_name + ".cmd")
            f.write_text('@echo off\r\n"%s" "%s" %s %%*\r\n' % (sys.executable, str(stub_path), kind), encoding="utf-8")
        else:
            f = fakebin / bin_name
            f.write_text('#!/usr/bin/env python3\nimport sys\nsys.path.insert(0, %r)\nexec(compile(open(%r, encoding="utf-8").read(), %r, "exec"))\n' % (str(stub_path), str(stub_path), str(stub_path)), encoding="utf-8")
            # Simpler portable exec: invoke stub directly with kind argument
            f.write_text('#!/bin/sh\nexec "%s" "%s" "%s" "$@"\n' % (sys.executable, str(stub_path), kind), encoding="utf-8")
            f.chmod(0o755)
    return


class CrossAgentTestBase(unittest.TestCase):
    def setUp(self):
        self.td_ctx = tempfile.TemporaryDirectory()
        self.td = Path(self.td_ctx.name)
        self.old_env = dict(os.environ)
        # Clear host-detection / custom-agent envs so tests are hermetic
        for k in list(os.environ):
            if k.startswith(("ECT_AGENT", "CODEBUDDY_", "WORKBUDDY_", "CLAUDE", "CODEX_", "FAKE_CLI_")) or k in ("KIMI_CODE_HOME", "ECT_PROBE_CUSTOM"):
                # Keep WorkBuddy binary lookup envs that are needed? We patch PATH explicitly; bundled fallback tested via mock.
                if k in ("CODEBUDDY_NODE_BIN",):
                    continue
                os.environ.pop(k, None)
        self.stub = self.td / "fake_cli_stub.py"
        self.stub.write_text(STUB_PY, encoding="utf-8")
        self.fakebin = self.td / "fakebin"
        self.log_file = self.td / "calls.jsonl"
        os.environ["FAKE_CLI_LOG"] = str(self.log_file)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old_env)
        self.td_ctx.cleanup()

    def make_bins(self, specs):
        install_fake_bins(self.fakebin, self.stub, specs)
        os.environ["PATH"] = str(self.fakebin) + os.pathsep + self.old_env.get("PATH", "")


class ProfileResolutionTests(CrossAgentTestBase):
    def test_explicit_profiles_and_aliases_and_login(self):
        self.make_bins([
            ("codebuddy", "codebuddy"), ("codebuddy", "cbc"), ("claude", "claude"), ("codex", "codex"),
            ("gemini", "gemini"), ("kimi", "kimi"), ("opencode", "opencode"), ("cursor", "cursor-agent"),
        ])
        cases = {
            "codebuddy": ["-p", "--no-session-persistence"],
            "claude": ["-p"],
            "codex": ["exec", "--skip-git-repo-check"],
            "gemini": ["-p"],
            "opencode": ["run"],
            "cursor": ["-p", "--output-format", "text"],
        }
        for kind, flags in cases.items():
            with self.subTest(kind=kind):
                argv, mode = tb.resolve_agent_cmd(agent=kind)
                self.assertIsNotNone(argv, mode)
                self.assertEqual(mode, kind)
                self.assertEqual(argv[1:1 + len(flags)], flags)
                for bad in ("--yolo", "--auto", "--force", "acceptEdits", "auto_edit", "--skip-trust", "--allowedTools"):
                    self.assertNotIn(bad, argv)
                login = tb.login_command_for(argv, mode)
                self.assertTrue(login, kind)

        # Kimi print mode auto-approves regular writes per official docs: bridge must NOT spawn it.
        for alias in ("kimi", "kimi-code"):
            k_argv, k_msg = tb.resolve_agent_cmd(agent=alias)
            self.assertIsNone(k_argv)
            self.assertIn("自动放行", k_msg)
        self.assertEqual(tb.login_command_for(["kimi"], "kimi"), "kimi login")
        self.assertEqual(tb.resolve_agent_cmd(agent="gemini-cli")[1], "gemini")
        self.assertEqual(tb.resolve_agent_cmd(agent="workbuddy")[1], "codebuddy")
        cb_cbc, m_cbc = tb.resolve_agent_cmd(agent="cbc")
        self.assertIsNotNone(cb_cbc)
        self.assertEqual(m_cbc, "codebuddy")  # resolves codebuddy bin first per profile bins order

        lo = tb.login_command_for(tb.resolve_agent_cmd(agent="opencode")[0], "opencode")
        self.assertIn("auth", lo) and self.assertIn("login", lo)
        lc = tb.login_command_for(tb.resolve_agent_cmd(agent="cursor")[0], "cursor")
        self.assertIn("login", lc)

    def test_explicit_unknown_bundled_and_missing_agent_no_silent_fallback(self):
        self.make_bins([("claude", "claude")])
        argv, msg = tb.resolve_agent_cmd(agent="codebuddy-bundled")
        self.assertIsNone(argv)
        self.assertIn("未知 agent", msg)
        # Explicit gemini not installed while claude IS installed -> must return error, not silently pick claude
        argv, err = tb.resolve_agent_cmd(agent="gemini")
        self.assertIsNone(argv)
        self.assertIn("gemini", err)
        # Unknown name gives available list
        argv2, err2 = tb.resolve_agent_cmd(agent="nonexistent-xyz")
        self.assertIsNone(argv2)
        self.assertIn("未知 agent", err2)

    def test_cursor_generic_agent_bin_only_when_explicit(self):
        # Only generic `agent` binary exists (no cursor-agent). Simulate PATH via mock.which.
        real_which = shutil.which
        def fake_which(name):
            if name == "agent":
                return "/fake/agent"
            if name in ("codebuddy", "cbc"):
                return None
            return None
        with mock.patch("shutil.which", side_effect=fake_which):
            a_exp, m_exp = tb.resolve_agent_cmd(agent="cursor")
            self.assertIsNotNone(a_exp)
            self.assertEqual(m_exp, "cursor")
            self.assertEqual(a_exp[0], "/fake/agent")
            a_auto, m_auto = tb.resolve_agent_cmd()
            self.assertIsNone(a_auto, "blind auto-detection must never pick generic `agent` binary")

    def test_custom_placeholders_stdin_and_env(self):
        argv, mode = tb.resolve_agent_cmd(agent_cmd='myagent -p "{prompt}"')
        self.assertEqual(mode, "custom")
        self.assertIn("-p", argv)
        self.assertNotIn("{prompt}", " ".join(argv))
        argv2, _ = tb.resolve_agent_cmd(agent_cmd="myagent run {stdin}")
        self.assertNotIn("{stdin}", argv2)
        self.assertTrue(tb.agent_stdin_needed("custom", agent_cmd="myagent run {stdin}"))
        self.assertFalse(tb.agent_stdin_needed("custom", agent_cmd="myagent run"))
        with mock.patch.dict(os.environ, {"ECT_AGENT_LOGIN_CMD": "myagent auth login"}):
            self.assertEqual(tb.login_command_for(["myagent"], "custom"), "myagent auth login")

    def test_external_profiles_json_rejects_auto_approve_flags(self):
        self.make_bins([("qwen", "qwen")])
        pj = self.td / "agents.json"
        pj.write_text(json.dumps({
            "qwen": {"label": "通义灵码 CLI", "argv": ["qwen", "--prompt", "{prompt}", "--yolo"],
                     "login_tail": ["auth"], "supports_probe": True}
        }, ensure_ascii=False), encoding="utf-8")
        with self.assertRaises(ValueError):
            ap_reg.load_profiles(str(pj))
        # Clean custom profile without auto-approval flags is accepted.
        pj.write_text(json.dumps({
            "qwen": {"label": "通义灵码 CLI", "argv": ["qwen", "--prompt", "{prompt}"],
                     "login_tail": ["login"], "supports_probe": True}
        }, ensure_ascii=False), encoding="utf-8")
        self.assertIn("qwen", ap_reg.load_profiles(str(pj)))
        argv, mode = tb.resolve_agent_cmd(agent="qwen", profiles_file=str(pj))
        self.assertIsNotNone(argv, mode)
        self.assertIn("--prompt", argv)
        # Custom --agent-cmd with auto-approval flags is refused before spawning.
        c_argv, c_err = tb.resolve_agent_cmd(agent_cmd="myagent -p --permission-mode acceptEdits")
        self.assertIsNone(c_argv)
        self.assertIn("拒绝", c_err)
        c_argv2, _ = tb.resolve_agent_cmd(agent_cmd="myagent -p --dangerously-skip-permissions")
        self.assertIsNone(c_argv2)
        # Missing explicit profiles file -> clean (None, msg), not exception
        a_none, msg = tb.resolve_agent_cmd(agent="claude", profiles_file=str(self.td / "nope.json"))
        self.assertIsNone(a_none)
        self.assertIn("not found", msg)
        bad = self.td / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            ap_reg.load_profiles(str(bad))

    def test_clean_child_env_preserves_sandbox_and_approval_settings(self):
        with mock.patch.dict(os.environ, {
            "SANDBOX_MODE": "strict", "CODEX_SANDBOX": "seatbelt", "CODEBUDDY_HOOK_POLICY": "ask",
            "GEMINI_API_KEY": "secret-key", "KIMI_CODE_HOME": "/custom/kimi",
            "OPENCODE_PERMISSION": '{"edit":"ask"}',
        }):
            env = tb.clean_child_env()
        self.assertEqual(env.get("SANDBOX_MODE"), "strict")
        self.assertEqual(env.get("CODEX_SANDBOX"), "seatbelt")
        self.assertEqual(env.get("CODEBUDDY_HOOK_POLICY"), "ask")
        self.assertEqual(env.get("GEMINI_API_KEY"), "secret-key")
        self.assertEqual(env.get("KIMI_CODE_HOME"), "/custom/kimi")
        self.assertEqual(env.get("OPENCODE_PERMISSION"), '{"edit":"ask"}')

    def test_skill_frontmatter_cross_agent_compatible(self):
        txt = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        fm = txt.split("---")[1]
        fields = {}
        for line in fm.splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                fields[k.strip()] = v.strip()
        name = fields.get("name", "")
        self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertEqual(name, "exam-cram-tutor")
        self.assertTrue(1 <= len(fields.get("description", "")) <= 1024)
        self.assertTrue(set(fields) <= {"name", "description", "license", "compatibility", "metadata"}, sorted(fields))

    def test_list_agents_cli_json(self):
        self.make_bins([("codebuddy", "codebuddy")])
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "tutor_bridge.py"), "--list-agents"],
                           capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = json.loads(r.stdout)
        kinds = {x["kind"] for x in rows}
        self.assertTrue({"codebuddy", "claude", "codex", "gemini", "opencode", "cursor"} <= kinds)
        self.assertNotIn("kimi", kinds)
        cbrow = next(x for x in rows if x["kind"] == "codebuddy")
        self.assertTrue(cbrow["available"])
        self.assertTrue(cbrow["loginCommand"])


class PreflightProbeTests(CrossAgentTestBase):
    def _preflight(self, kind=None, agent_cmd=None, extra_env=None, profiles_file=None):
        src = self.td / ("src_" + (kind or "custom"))
        if not src.exists():
            shutil.copytree(EXAMPLE_SRC, src)
        env = dict(os.environ)
        env.update(extra_env or {})
        cmd = [sys.executable, "-B", str(SCRIPTS / "tutor_bridge.py"), "--src", str(src),
               "--out", str(self.td / (src.name + ".html")), "--preflight", "--probe-auth", "--probe-timeout", "20"]
        if kind:
            cmd += ["--agent", kind]
        if agent_cmd:
            cmd += ["--agent-cmd", agent_cmd]
        if profiles_file:
            cmd += ["--agent-profiles", str(profiles_file)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_builtin_profiles_probe_ok_auth_and_perm(self):
        self.make_bins([
            ("claude", "claude"), ("codex", "codex"), ("gemini", "gemini"),
            ("kimi", "kimi"), ("opencode", "opencode"), ("cursor", "cursor-agent"),
        ])
        for kind in ("claude", "codex", "gemini", "opencode", "cursor"):
            with self.subTest(kind=kind):
                res = self._preflight(kind=kind)
                self.assertTrue(res["agentReady"], res)
                self.assertEqual(res["agentMode"], kind)
                self.assertEqual(res["probeStatus"], "ok", res)
                self.assertTrue(res["loginCmd"])
                self.assertIn("--agent", res["startCmd"])
                self.assertIn(kind, res["startCmd"])
        self.assertEqual(self._preflight(kind="gemini", extra_env={"FAKE_CLI_AUTH_FAIL": "1"})["probeStatus"], "auth_required")
        self.assertEqual(self._preflight(kind="opencode", extra_env={"FAKE_CLI_PERM_FAIL": "1"})["probeStatus"], "permission_denied")
        kimi_res = self._preflight(kind="kimi")
        self.assertFalse(kimi_res["agentReady"])

    def test_stdin_profile_probe_and_custom_skip(self):
        # Custom profile with prompt_via=stdin via --agent-profiles
        self.make_bins([("mybot", "mybot")])
        # Wrap mybot bin to stdinbot kind by giving a dedicated .cmd/posix script
        if os.name == "nt":
            (self.fakebin / "stdinbot.cmd").write_text(
                '@echo off\r\n"%s" "%s" stdinbot %%*\r\n' % (sys.executable, str(self.stub)), encoding="utf-8")
        else:
            sp = self.fakebin / "stdinbot"
            sp.write_text('#!/bin/sh\nexec "%s" "%s" stdinbot "$@"\n' % (sys.executable, str(self.stub)), encoding="utf-8")
            sp.chmod(0o755)
        pj = self.td / "p.json"
        pj.write_text(json.dumps({
            "stdinbot": {"label": "Stdin Bot", "bins": ["stdinbot"],
                         "args": ["--prompt-from-stdin"], "prompt_via": "stdin", "supports_probe": True}
        }), encoding="utf-8")
        res = self._preflight(kind="stdinbot", profiles_file=pj, extra_env={"FAKE_CLI_READ_STDIN": "1"})
        # stub in stdinbot kind reads stdin itself
        self.assertEqual(res["probeStatus"], "ok", res)
        self.assertEqual(res["agentMode"], "stdinbot")

        # Default custom --agent-cmd skips probe
        res2 = self._preflight(agent_cmd='"%s" "%s" custombot' % (sys.executable, self.stub))
        self.assertEqual(res2["probeStatus"], "skipped_custom", res2)


class EndToEndCrossCliRewriteTests(CrossAgentTestBase):
    def _run_one(self, kind=None, agent_cmd=None, profiles_file=None, extra_env=None, question_id="q-fake-1"):
        src = self.td / ("e2e_" + (kind or "custom") + "_" + question_id)
        shutil.copytree(EXAMPLE_SRC, src)
        out = self.td / (src.name + ".html")
        env_extra = dict(extra_env or {})
        old_patch = {}
        for k, v in env_extra.items():
            old_patch[k] = os.environ.get(k)
            os.environ[k] = v
        try:
            b = tb.Bridge(src, out, 19992, "tok-x", agent_cmd=agent_cmd, agent=kind, agent_timeout=40,
                          profiles_file=profiles_file)
            b.build()
            info = b.start_rewrite({"confirmed": True, "questions": [{"id": question_id, "kp": "kp-1-2", "text": "跨 agent 测试疑问"}]})
            deadline = time.time() + 50
            while time.time() < deadline:
                st = dict(b.jobs[info["job"]])
                if st["state"] != "running":
                    break
                time.sleep(0.1)
            return st, src, out, b
        finally:
            for k, v in old_patch.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_end_to_end_each_builtin_cli(self):
        self.make_bins([
            ("claude", "claude"), ("codex", "codex"), ("gemini", "gemini"),
            ("kimi", "kimi"), ("opencode", "opencode"), ("cursor", "cursor-agent"),
        ])
        for kind in ("claude", "codex", "gemini", "opencode", "cursor"):
            with self.subTest(kind=kind):
                st, src, out, b = self._run_one(kind=kind)
                self.assertEqual(st["state"], "done", st)
                self.assertIn("跨CLI改写标记" + kind, (src / "nodes" / "kp-1-2.html").read_text(encoding="utf-8"))
                # Tamper with outline.json in stage must not be merged into live
                od = json.loads((src / "outline.json").read_text(encoding="utf-8"))
                self.assertEqual(od["course"], "数据结构")
                self.assertEqual(st["resolvedIds"], ["q-fake-1"])
                self.assertTrue(out.exists())
                self.assertIn(kind, b.start_cmd)
                self.assertEqual(bt.build(src, write=False)["warnings"], [])

    def test_end_to_end_custom_stdin_placeholder(self):
        self.make_bins([("stdinbot", "stdinbot")])
        stdin_dump = self.td / "stdin_dump.txt"
        custom = '"%s" "%s" stdinbot {stdin}' % (sys.executable, self.stub)
        st, src, out, b = self._run_one(agent_cmd=custom, extra_env={"FAKE_STDIN_DUMP": str(stdin_dump)})
        self.assertEqual(st["state"], "done", st)
        self.assertTrue(stdin_dump.is_file())
        dumped = stdin_dump.read_text(encoding="utf-8")
        self.assertIn("跨 agent 测试疑问", dumped)
        self.assertIn("q-fake-1", dumped)
        self.assertIn("跨CLI改写标记stdinbot", (src / "nodes" / "kp-1-2.html").read_text(encoding="utf-8"))

    def test_end_to_end_external_profile_via_profiles_file(self):
        self.make_bins([("qwen", "qwen")])
        pj = self.td / "agents.json"
        pj.write_text(json.dumps({
            "qwen": {"label": "Qwen Fake", "bins": ["qwen"], "args": ["-p", "{prompt}"], "login_tail": ["login"]}
        }), encoding="utf-8")
        # Stub kind is "qwen" via bin name qwen: make_bins set wrapper kind="qwen", rules in stub accept -p for qwen
        st, src, out, b = self._run_one(kind="qwen", profiles_file=str(pj))
        self.assertEqual(st["state"], "done", st)
        self.assertIn("跨CLI改写标记qwen", (src / "nodes" / "kp-1-2.html").read_text(encoding="utf-8"))
        self.assertIn("Qwen Fake", b._bridge_label())


class InstallSkillScriptTests(unittest.TestCase):
    def setUp(self):
        self.td_ctx = tempfile.TemporaryDirectory()
        self.td = Path(self.td_ctx.name)
        self.home = self.td / "home"
        self.home.mkdir()
        self.script = SCRIPTS / "install_skill.py"

    def tearDown(self):
        self.td_ctx.cleanup()

    def run_cli(self, *args, env=None):
        e = dict(os.environ)
        if env:
            e.update(env)
        r = subprocess.run([sys.executable, "-B", str(self.script)] + [str(a) for a in args],
                           capture_output=True, text=True, encoding="utf-8", env=e)
        return r.returncode, json.loads(r.stdout), (r.stderr or "")

    def test_list_and_copy_skip_force_backup_and_no_state_files(self):
        rc, rows, _ = self.run_cli("--list")
        self.assertEqual(rc, 0)
        tmap = {x["target"] for x in rows}
        self.assertTrue({"claude", "codex", "gemini", "kimi", "opencode", "cursor", "workbuddy", "shared-agents"} <= tmap)

        rc, d1, _ = self.run_cli("--targets", "claude,gemini", "--home", self.home)
        self.assertEqual(rc, 0, d1)
        for sub in (".claude", ".gemini"):
            dest = self.home / sub / "skills" / "exam-cram-tutor"
            self.assertTrue((dest / "SKILL.md").is_file())
            self.assertTrue((dest / "scripts" / "calc_weights.py").is_file())
            self.assertTrue((dest / "references" / "cross-agent.md").is_file())
            self.assertFalse((dest / "examples" / "src" / ".ect-bridge.json").exists())
            self.assertFalse(any(p.name == "__pycache__" for p in dest.rglob("__pycache__")))

        # Skip without --force -> rc 3
        marker = self.home / ".claude" / "skills" / "exam-cram-tutor" / "LOCAL_NOTE.txt"
        marker.write_text("keep me", encoding="utf-8")
        rc, d2, _ = self.run_cli("--targets", "claude", "--home", self.home)
        self.assertEqual(rc, 3)
        self.assertFalse(d2["ok"])
        self.assertEqual(d2["results"][0]["status"], "skipped_exists")
        self.assertTrue(marker.is_file())

        # --force backs up then replaces cleanly
        rc, d3, _ = self.run_cli("--targets", "claude", "--home", self.home, "--force")
        self.assertEqual(rc, 0, d3)
        self.assertFalse(marker.exists())
        bpath = Path(d3["results"][0]["backup"])
        self.assertTrue((bpath / "LOCAL_NOTE.txt").is_file())
        self.assertTrue((bpath / "SKILL.md").is_file())

    def test_dry_run_auto_detection_and_kimi_home(self):
        (self.home / ".claude").mkdir()
        (self.home / ".kimi-code").mkdir()
        empty_path = self.td / "empty_path"
        empty_path.mkdir()
        with mock.patch.dict(os.environ, {"PATH": str(empty_path)}):
            rc, d, _ = self.run_cli("--targets", "auto", "--home", self.home, "--dry-run", env={"PATH": str(empty_path)})
        self.assertEqual(rc, 0)
        tg = sorted(x["target"] for x in d["results"])
        self.assertEqual(tg, ["claude", "kimi"], "auto must detect exactly claude and kimi from config dirs")
        self.assertFalse((self.home / ".claude" / "skills").exists(), "dry-run wrote files")

        custom_kimi = self.td / "custom-kimi-home"
        rc, d2, _ = self.run_cli("--targets", "kimi", "--home", self.home, env={"KIMI_CODE_HOME": str(custom_kimi)})
        self.assertEqual(rc, 0)
        self.assertTrue((custom_kimi / "skills" / "exam-cram-tutor" / "SKILL.md").is_file())

    def test_project_scope_context_file_idempotent_and_link_fallback(self):
        proj = self.td / "proj"
        proj.mkdir()
        ctx = proj / "AGENTS.md"
        ctx.write_text("# 项目原有规则\n不要删除我\n", encoding="utf-8")
        rc, d1, _ = self.run_cli("--targets", "claude,codex", "--scope", "project", "--project-dir", proj, "--context-file", ctx)
        self.assertEqual(rc, 0, d1)
        self.assertTrue((proj / ".claude" / "skills" / "exam-cram-tutor" / "SKILL.md").is_file())
        self.assertTrue((proj / ".agents" / "skills" / "exam-cram-tutor" / "SKILL.md").is_file())
        txt1 = ctx.read_text(encoding="utf-8")
        self.assertIn("不要删除我", txt1)
        self.assertEqual(txt1.count("EXAM-CRAM-TUTOR:START"), 1)

        rc, d2, _ = self.run_cli("--targets", "claude,codex", "--scope", "project", "--project-dir", proj, "--context-file", ctx)
        self.assertEqual(rc, 0)
        txt2 = ctx.read_text(encoding="utf-8")
        self.assertEqual(txt1, txt2, "second identical run must be idempotent and unchanged")
        self.assertTrue(d2["contextFiles"][0]["status"] == "unchanged")

        # --link: either symlinks or safely falls back to copy
        custom_skills = self.td / "linked-skills"
        rc, d3, _ = self.run_cli("--link", "--target-dir", custom_skills)
        self.assertEqual(rc, 0, d3)
        self.assertIn(d3["results"][0]["status"], ("linked", "copied_fallback_from_link", "already_linked"))
        self.assertTrue((custom_skills / "exam-cram-tutor" / "SKILL.md").is_file())

    def test_shared_agents_target(self):
        rc, d, _ = self.run_cli("--targets", "shared-agents", "--home", self.home)
        self.assertEqual(rc, 0, d)
        self.assertTrue((self.home / ".agents" / "skills" / "exam-cram-tutor" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
