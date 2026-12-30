#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Safety-net regression tests for exam-cram-tutor (stdlib unittest only).

Run:
    python -m unittest discover -s tests -v

All tests copy examples/src into isolated temp directories; they never touch
user tutorials or the repository's example files.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_tutorial as bt  # noqa: E402
import tutor_bridge as tb  # noqa: E402

PAST_AND_QUIZ = """
<div class="past-q"><div class="pq-src">教材例 1</div><p class="pq-q">$1+1=?$</p>
<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：2</span></p><p>解析：加法。</p></div></details></div>
<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span> $2+2=?$</div>
<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：4</span></p><p>解析：加法。</p></div></details></div>
"""


class RetentionTests(unittest.TestCase):
    def test_past_answer_change_detected(self):
        bad = PAST_AND_QUIZ.replace("答案：2", "答案：3")
        diffs = tb.check_content_retention(PAST_AND_QUIZ, bad)
        self.assertTrue(any("真题 #1 答案键变化" in d for d in diffs), diffs)

    def test_quiz_answer_change_detected(self):
        bad = PAST_AND_QUIZ.replace("答案：4", "答案：5")
        diffs = tb.check_content_retention(PAST_AND_QUIZ, bad)
        self.assertTrue(any("自测 #1 答案键变化" in d for d in diffs), diffs)

    def test_nested_fml_inside_ans_key_detected(self):
        old = ('<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span> 题</div>'
               '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
               '<p><span class="ans-key">答案：<span class="fml">$6$</span>（种）</span></p><p>解析：a</p>'
               '</div></details></div>')
        new = old.replace("（种）", "（个）")
        self.assertTrue(tb.check_content_retention(old, new), "nested ans-key tail change must be caught")

    def test_legacy_pq_key_to_ans_key_not_false_positive(self):
        old = ('<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span> 题</div>'
               '<div class="quiz-a"><p>答案：<span class="pq-key">B</span></p><p>解析：x</p></div></div>')
        new = ('<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span> 题</div>'
               '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
               '<p><span class="ans-key">答案：B</span></p><p>解析：x</p></div></details></div>')
        self.assertEqual(tb.check_content_retention(old, new), [])

    def test_declared_replacement_allows_item(self):
        bad = PAST_AND_QUIZ.replace("答案：2", "答案：22")
        diffs = tb.check_content_retention(PAST_AND_QUIZ, bad, declared=["kp-1:past#1"], node_id="kp-1")
        self.assertEqual(diffs, [])

    def test_pq_q_opts_and_count_still_protected(self):
        bad_q = PAST_AND_QUIZ.replace("$1+1=?$", "$1+2=?$")
        self.assertTrue(tb.check_content_retention(PAST_AND_QUIZ, bad_q))
        bad_num = PAST_AND_QUIZ.replace(
            '</div>\n<div class="quiz-item">',
            '</div>\n<div class="past-q"><p class="pq-q">extra</p></div>\n<div class="quiz-item">')
        self.assertTrue(tb.check_content_retention(PAST_AND_QUIZ, bad_num))

    def test_quiz_growth_only_allowed_for_upgrade_and_keeps_old_items(self):
        extra = ('<div class="quiz-item"><div class="quiz-q"><span class="qn">Q2</span> 追加</div>'
                 '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
                 '<p><span class="ans-key">答案：5</span></p></div></details></div>')
        grown = PAST_AND_QUIZ + extra
        self.assertTrue(tb.check_content_retention(PAST_AND_QUIZ, grown, allow_quiz_growth=False))
        self.assertEqual(tb.check_content_retention(PAST_AND_QUIZ, grown, allow_quiz_growth=True), [])
        changed_old = grown.replace("答案：4", "答案：9")
        self.assertTrue(tb.check_content_retention(PAST_AND_QUIZ, changed_old, allow_quiz_growth=True))


class MergeAndRevTests(unittest.TestCase):
    def test_three_way_merge_disjoint_and_conflict(self):
        base = "a\nb\nc\nd\ne\n"
        live = "a\nLIVE\nc\nd\ne\n"
        staged = "a\nb\nc\nd\nSTAGED\n"
        self.assertEqual(tb.merge_concurrent_text(base, live, staged), "a\nLIVE\nc\nd\nSTAGED\n")
        with self.assertRaises(ValueError):
            tb.merge_concurrent_text(base, "a\nLIVE\nc\nd\ne\n", "a\nSTAGED\nc\nd\ne\n")

    def test_next_batch_rev_uses_global_max(self):
        revs = {"nodes": {"a": {"rev": 3}, "b": {"rev": 12}}}
        self.assertEqual(tb.next_batch_rev(revs, 0), 13)
        self.assertEqual(tb.next_batch_rev(revs, 20), 21)


class FragmentValidationTests(unittest.TestCase):
    def test_valid_fragment_passes(self):
        kp = ('<div class="terms"><div class="term"><div class="term-hd"><span class="def">群</span></div>'
              '<div class="quote">原话</div><div class="sym">符号：<span class="fml">$G$</span></div>'
              '<div class="plain">通俗：集合加运算</div></div></div>')
        self.assertEqual(tb.validate_node_fragment(kp + PAST_AND_QUIZ), [])

    def test_rejects_bad_structures_and_security(self):
        self.assertTrue(tb.validate_node_fragment(PAST_AND_QUIZ + '<div class="unclosed">'))
        self.assertTrue(tb.validate_node_fragment(PAST_AND_QUIZ + '<script>alert(1)</script>'))
        self.assertTrue(tb.validate_node_fragment(PAST_AND_QUIZ.replace('<div class="past-q">', '<div class="past-q" onclick="x()">')))
        self.assertTrue(tb.validate_node_fragment(PAST_AND_QUIZ + '<h3>小标题</h3>'))
        self.assertTrue(tb.validate_node_fragment(PAST_AND_QUIZ + '<div class="callout">提示</div>'))
        no_ans = PAST_AND_QUIZ.replace('<p><span class="ans-key">答案：4</span></p>', '')
        self.assertTrue(tb.validate_node_fragment(no_ans))


class BuildGateTests(unittest.TestCase):
    def test_official_example_has_zero_warnings(self):
        res = bt.build(ROOT / "examples" / "src", write=False)
        self.assertEqual(res["warnings"], [])

    def test_multi_select_without_data_multi_warns(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(ROOT / "examples/src", src)
            f = next(src.glob("nodes/*.html"))
            t = f.read_text(encoding="utf-8")
            t += ('<div class="quiz-item"><div class="quiz-q"><span class="qn">Q99</span> 多选</div>'
                  '<ol class="q-opts" data-answer="AC"><li>甲</li><li>乙</li><li>丙</li></ol>'
                  '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
                  '<p><span class="ans-key">答案：AC</span></p></div></details></div>')
            f.write_text(t, encoding="utf-8")
            res = bt.build(src, write=False)
            self.assertTrue(any("data-multi" in w for w in res["warnings"]), res["warnings"])

    def test_strict_flag_fails_on_warning(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(ROOT / "examples/src", src)
            d = json.loads((src / "outline.json").read_text(encoding="utf-8"))
            d["scorePath"] = d["scorePath"][:1]
            (src / "outline.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(
                [sys.executable, str(SCRIPTS / "build_tutorial.py"), "--src", str(src),
                 "--out", str(Path(td) / "o.html"), "--strict"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


class LoginAndEnvTests(unittest.TestCase):
    def test_login_command_uses_standard_interactive_cli(self):
        standalone = tb.login_command_for(["/usr/local/bin/codebuddy", "-p"], "codebuddy")
        self.assertIn("codebuddy", standalone)
        self.assertNotIn("python", standalone.lower())
        cbc = tb.login_command_for(["cbc", "-p"], "cbc")
        self.assertIn("cbc", cbc)

    def test_child_env_preserves_parent_sandbox_and_injects_no_credentials(self):
        import os
        b = tb.Bridge.__new__(tb.Bridge)
        b.agent_cmd = None
        from unittest import mock
        with mock.patch.dict(os.environ, {"SANDBOX_LEVEL": "strict", "CODEX_SANDBOX": "seatbelt"}, clear=False):
            os.environ.pop("CODEBUDDY_AUTH_FILE_PATH", None)
            env = b.child_env("codebuddy")
            self.assertEqual(env.get("SANDBOX_LEVEL"), "strict")
            self.assertEqual(env.get("CODEX_SANDBOX"), "seatbelt")
            self.assertNotIn("CODEBUDDY_AUTH_FILE_PATH", env)

    def test_template_403_reload_guarded_and_js_valid(self):
        tpl = (ROOT / "assets/template.html").read_text(encoding="utf-8")
        self.assertIn("function reloadForBridgeToken()", tpl)
        self.assertEqual(tpl.count("reloadForBridgeToken()"), 3)  # 1 def + 2 call sites
        # no unguarded setTimeout reload right after a token branch
        token_blocks = re.findall(r"res\.state === 'token'\) \{([\s\S]{0,400}?)\n\s*\}", tpl)
        self.assertTrue(token_blocks)
        for blk in token_blocks:
            self.assertIn("reloadForBridgeToken()", blk)
        if shutil.which("node"):
            scripts = re.findall(r'<script(?![^>]*src=)[^>]*>([\s\S]*?)</script>', tpl, re.I)
            concrete = [s for s in scripts if "{{" not in s]
            self.assertTrue(concrete, "expected concrete inline JS blocks")
            with tempfile.TemporaryDirectory() as td:
                for i, s in enumerate(concrete):
                    p = Path(td) / ("t%d.js" % i)
                    p.write_text(s, encoding="utf-8")
                    r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
                    self.assertEqual(r.returncode, 0, r.stderr)


class BridgeEndToEndTests(unittest.TestCase):
    def setUp(self):
        self.td_ctx = tempfile.TemporaryDirectory()
        self.td = Path(self.td_ctx.name)
        self.src = self.td / "src"
        shutil.copytree(ROOT / "examples/src", self.src)
        self.out = self.td / "tutorial.html"
        d = json.loads((self.src / "outline.json").read_text(encoding="utf-8"))
        self.nid = None
        self.rel = None
        for p in d["pages"]:
            for c in p.get("children") or []:
                if c.get("mode") == "skim":
                    continue
                self.nid = c["id"]
                self.rel = c["file"]
                break
            if self.nid:
                break
        self.node_path = self.src / self.rel

    def tearDown(self):
        self.td_ctx.cleanup()

    def _make_bridge(self, script_text, timeout=60):
        script = self.td / "fake_agent.py"
        script.write_text(script_text, encoding="utf-8")
        agent_cmd = '"%s" "%s"' % (sys.executable, script)
        b = tb.Bridge(self.src, self.out, 19991, "tok-test", agent_cmd=agent_cmd, agent_timeout=timeout)
        b.build()
        return b

    def _run_and_wait(self, b, questions=None):
        if questions is None:
            questions = [{"id": "q-1", "kp": self.nid, "type": "没看懂定义", "text": "测试"}]
        info = b.start_rewrite({"confirmed": True, "questions": questions})
        jid = info["job"]
        deadline = time.time() + 90
        while time.time() < deadline:
            st = dict(b.jobs[jid])
            if st["state"] != "running":
                return st
            time.sleep(0.1)
        self.fail("rewrite job timed out in test")

    def test_e2e_wrong_past_answer_and_unclosed_div_rolled_back(self):
        orig = self.node_path.read_text(encoding="utf-8")
        fake = (
            "import json, pathlib, re\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = re.sub(r'(<div class=\"past-q\">.*?<span class=\"ans-key\">)(.*?)(</span>)',"
            " lambda m: m.group(1)+'WRONG_ANS'+m.group(3), t, count=1, flags=re.S)\n"
            "t += '\\n<div class=\"unclosed\">\\n'\n"
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'x'}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        st = self._run_and_wait(b)
        self.assertEqual(st["state"], "error", st)
        self.assertEqual(self.node_path.read_text(encoding="utf-8"), orig, "node file must be restored")
        self.assertNotIn("WRONG_ANS", self.out.read_text(encoding="utf-8"))

    def test_e2e_new_build_warning_rolled_back(self):
        orig = self.node_path.read_text(encoding="utf-8")
        # Inject a brand-new quiz-item missing ans-key via valid-looking HTML to trigger incremental warning gate
        fake = (
            "import json, pathlib\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "extra = '<div class=\"quiz-item\"><div class=\"quiz-q\"><span class=\"qn\">Q88</span> 新题</div></div>'\n"
            "t = t + '\\n' + extra + '\\n'\n"
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'x'}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        st = self._run_and_wait(b)
        # Either rejected by structure check (missing ans-key) or quiz count / incremental warning gate
        self.assertEqual(st["state"], "error", st)
        self.assertEqual(self.node_path.read_text(encoding="utf-8"), orig)

    def test_e2e_outline_and_pages_tampering_reverted_but_valid_rewrite_succeeds(self):
        orig_node = self.node_path.read_text(encoding="utf-8")
        outline_p = self.src / "outline.json"
        orig_outline = outline_p.read_text(encoding="utf-8")
        mock_p = self.src / "pages/mock.html"
        orig_mock = mock_p.read_text(encoding="utf-8")
        # Replace first plain block content in knowledge section only
        fake = (
            "import json, pathlib\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "import re\n"
            "t2 = re.sub(r'(<div class=\"plain\">).*?(</div>)', r'\\g<1>通俗：测试改后的人话\\g<2>', t, count=1, flags=re.S)\n"
            "assert t2 != t, 'expected a plain block to replace'\n"
            "p.write_text(t2, encoding='utf-8')\n"
            "pathlib.Path('outline.json').write_text('{\"course\":\"HACKED\",\"pages\":[]}', encoding='utf-8')\n" +
            "mp = pathlib.Path('pages/mock.html')\n"
            "mp.write_text('HACKED MOCK', encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'例子类比','note':'改通俗解释','resolvedIds':['q-1']}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        st = self._run_and_wait(b)
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(outline_p.read_text(encoding="utf-8"), orig_outline)
        self.assertEqual(mock_p.read_text(encoding="utf-8"), orig_mock)
        self.assertIn("测试改后的人话", self.node_path.read_text(encoding="utf-8"))
        revs = json.loads((self.src / "revisions.json").read_text(encoding="utf-8"))
        self.assertIn(self.nid, revs["nodes"])
        self.assertIn("q-1", revs["resolved"])

    def test_e2e_timeout_terminates_and_keeps_original(self):
        orig = self.node_path.read_text(encoding="utf-8")
        fake = (
            "import pathlib, time\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8') + '\\n<!-- touched -->\\n'\n"
            "p.write_text(t, encoding='utf-8')\n"
            "time.sleep(30)\n"
        )
        b = self._make_bridge(fake, timeout=2)
        t0 = time.time()
        st = self._run_and_wait(b)
        elapsed = time.time() - t0
        self.assertEqual(st["state"], "error", st)
        self.assertLess(elapsed, 25, "timeout should terminate process promptly")
        self.assertEqual(self.node_path.read_text(encoding="utf-8"), orig)

    def test_apply_rejects_script_and_drift_accepts_valid(self):
        b = tb.Bridge(self.src, self.out, 19991, "tok-test", agent_cmd="dummy-cmd")
        b.build()
        orig = self.node_path.read_text(encoding="utf-8")
        with self.assertRaises(ValueError):
            b.apply({"kp": self.nid, "nodes": {self.nid: orig + "<script>alert(1)</script>"}})
        drifted = orig.replace("答案：", "答案：错", 1)
        with self.assertRaises(ValueError):
            b.apply({"kp": self.nid, "nodes": {self.nid: drifted}})
        self.assertEqual(self.node_path.read_text(encoding="utf-8"), orig)

        import re as _re
        good = _re.sub(r'(<div class="plain">).*?(</div>)', r'\g<1>通俗：apply 改后\g<2>', orig, count=1, flags=_re.S)
        self.assertNotEqual(good, orig)
        res = b.apply({"kp": self.nid, "nodes": {self.nid: good}})
        self.assertTrue(res["ok"])
        self.assertIn("apply 改后", self.node_path.read_text(encoding="utf-8"))

    def test_resolved_ids_only_marks_declared_submitted_questions(self):
        fake = (
            "import json, pathlib, re\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = re.sub(r'(<div class=\"plain\">).*?(</div>)', r'\\g<1>通俗：只解决第一条\\g<2>', t, count=1, flags=re.S)\n"
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'定义术语','note':'答第一条','resolvedIds':['q-a','q-not-submitted']}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        st = self._run_and_wait(b, [
            {"id": "q-a", "kp": self.nid, "text": "第一条"},
            {"id": "q-b", "kp": self.nid, "text": "第二条"},
        ])
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(st["resolvedIds"], ["q-a"])
        self.assertEqual(st["resolvedCount"], 1)
        self.assertEqual(st["questionCount"], 2)
        revs = json.loads((self.src / "revisions.json").read_text(encoding="utf-8"))
        self.assertIn("q-a", revs["resolved"])
        self.assertNotIn("q-b", revs["resolved"])
        self.assertNotIn("q-not-submitted", revs["resolved"])

    def test_missing_resolved_ids_defaults_to_empty(self):
        fake = (
            "import json, pathlib, re\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = re.sub(r'(<div class=\"plain\">).*?(</div>)', r'\\g<1>通俗：漏写总结字段\\g<2>', t, count=1, flags=re.S)\n"
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'未声明 resolvedIds'}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        st = self._run_and_wait(b, [{"id": "q-missing", "kp": self.nid, "text": "别误勾"}])
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(st["resolvedIds"], [])
        revs = json.loads((self.src / "revisions.json").read_text(encoding="utf-8"))
        self.assertNotIn("q-missing", revs["resolved"])

    def test_skim_upgrade_updates_mode_allows_quiz_append_and_keeps_live_outline_edits(self):
        outline_p = self.src / "outline.json"
        d = json.loads(outline_p.read_text(encoding="utf-8"))
        # Use an actual skim node from the outline for this test.
        skim_node = next(c for p in d["pages"] for c in (p.get("children") or []) if c.get("mode") == "skim")
        nid, rel = skim_node["id"], skim_node["file"]
        np = self.src / rel
        orig_text = np.read_text(encoding="utf-8")
        orig_quiz_count = len(bt.div_blocks(orig_text, "quiz-item"))
        extra_quiz = (
            '\n<div class="quiz-item"><div class="quiz-q"><span class="qn">Q2</span> 升级后补充自测</div>'
            '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
            '<p><span class="ans-key">答案：对</span></p><p>解析：补充题。</p></div></details></div>\n'
        )
        fake = (
            "import json, pathlib, re, time\n"
            "time.sleep(1.0)\n"
            "p = pathlib.Path(%r)\n" % rel +
            "t = p.read_text(encoding='utf-8')\n"
            "t = re.sub(r'(<div class=\"plain\">).*?(</div>)', r'\\g<1>通俗：skim 升级后的人话\\g<2>', t, count=1, flags=re.S)\n"
            "more_li = '<li><span class=\"mem-tag\">思路</span>升级补充：做判断题时先逐条核对算法五特性，尤其检查步骤是否一定能在有限步内停止；只要存在一条输入会让步骤无限循环，就违反有穷性，不能算算法，但它仍然是用语言写出来的一段程序代码。</li>'\n"
            "t = t.replace('</ol>', more_li + '</ol>', 1)\n"
            "t = t.rstrip() + %r + '\\n'\n" % extra_quiz +
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'扩充速览节','resolvedIds':['q-skim']}), encoding='utf-8')\n"
        )
        script = self.td / "fake_skim.py"
        script.write_text(fake, encoding="utf-8")
        b = tb.Bridge(self.src, self.out, 19991, "tok-test",
                      agent_cmd='"%s" "%s"' % (sys.executable, script), agent_timeout=60)
        b.build()
        info = b.start_rewrite({"confirmed": True, "questions": [{"id": "q-skim", "kp": nid, "type": "没看懂定义", "text": "讲深一点"}]})
        deadline = time.time() + 60
        time.sleep(0.3)
        # Concurrent external edit to live outline.json must survive bridge's mode update.
        live_d = json.loads(outline_p.read_text(encoding="utf-8"))
        live_d.setdefault("theme", {})["bodyFontSize"] = 18.5
        outline_p.write_text(json.dumps(live_d, ensure_ascii=False), encoding="utf-8")
        while time.time() < deadline:
            st = dict(b.jobs[info["job"]])
            if st["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(st["modeUpgrades"], {nid: "standard"})
        final_outline = json.loads(outline_p.read_text(encoding="utf-8"))
        self.assertEqual(tb.find_outline_node(final_outline, nid)["mode"], "standard")
        self.assertEqual(final_outline.get("theme", {}).get("bodyFontSize"), 18.5)
        final_node = np.read_text(encoding="utf-8")
        self.assertIn("skim 升级后的人话", final_node)
        self.assertIn("升级后补充自测", final_node)
        if orig_quiz_count == 1:
            self.assertEqual(len(bt.div_blocks(final_node, "quiz-item")), 2)
        self.assertEqual(bt.build(self.src, write=False)["warnings"], [])
        revs = json.loads((self.src / "revisions.json").read_text(encoding="utf-8"))
        self.assertIn("q-skim", revs["resolved"])
        self.assertIn("mode→standard", revs["nodes"][nid]["note"])
        prompt = (self.src / ".ect-rewrite" / "prompt.md").read_text(encoding="utf-8")
        self.assertIn("q-skim", prompt)
        self.assertIn("`resolvedIds` 必填", prompt)

    def test_concurrent_out_of_scope_edit_survives(self):
        b_probe = tb.Bridge(self.src, self.out, 19991, "tok-test", agent_cmd="dummy")
        scope_ids = set(info.id for info, _ in b_probe._scope_nodes(self.nid, 2))
        outside_id = next(nid for nid in b_probe.node_files if nid not in scope_ids)
        outside_p = self.src / b_probe.node_files[outside_id]
        outside_orig = outside_p.read_text(encoding="utf-8")
        fake = (
            "import json, pathlib, re, time\n"
            "time.sleep(1.2)\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = re.sub(r'(<div class=\"plain\">).*?(</div>)', r'\\g<1>通俗：范围内正常改写\\g<2>', t, count=1, flags=re.S)\n"
            "p.write_text(t, encoding='utf-8')\n"
            # Also tamper with an out-of-scope node inside the isolated stage copy.
            "op = pathlib.Path(%r)\n" % outside_p.relative_to(self.src).as_posix() +
            "op.write_text('STAGE_OUT_OF_SCOPE_TAMPER', encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'正常改写','resolvedIds':['q-out']}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        info = b.start_rewrite({"confirmed": True, "questions": [{"id": "q-out", "kp": self.nid, "text": "范围测试"}]})
        time.sleep(0.3)
        outside_p.write_text(outside_orig + "\n<!-- EXTERNAL_CONCURRENT_EDIT -->\n", encoding="utf-8")
        deadline = time.time() + 60
        while time.time() < deadline:
            st = dict(b.jobs[info["job"]])
            if st["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(st["state"], "done", st)
        self.assertIn("EXTERNAL_CONCURRENT_EDIT", outside_p.read_text(encoding="utf-8"))
        self.assertNotIn("STAGE_OUT_OF_SCOPE_TAMPER", outside_p.read_text(encoding="utf-8"))
        self.assertIn("范围内正常改写", self.node_path.read_text(encoding="utf-8"))

    def test_concurrent_same_node_disjoint_merges_and_overlap_aborts(self):
        orig = self.node_path.read_text(encoding="utf-8")
        plain_lines = [ln for ln in orig.splitlines() if 'class="plain"' in ln]
        self.assertGreaterEqual(len(plain_lines), 2)
        first_plain, second_plain = plain_lines[0], plain_lines[-1]

        merge_flag = self.td / "merge_agent_started.flag"
        fake_merge = (
            "import json, pathlib, re, time\n"
            "pathlib.Path(%r).write_text('started', encoding='utf-8')\n" % str(merge_flag) +
            "time.sleep(1.2)\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = t.replace(%r, %r, 1)\n" % (first_plain, '<div class="plain">通俗：AGENT_REWRITE</div>') +
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'合并测试','resolvedIds':['q-merge']}), encoding='utf-8')\n"
        )
        b1 = self._make_bridge(fake_merge)
        info = b1.start_rewrite({"confirmed": True, "questions": [{"id": "q-merge", "kp": self.nid, "text": "并发合并"}]})
        self._wait_flag(merge_flag)
        live_mid = self.node_path.read_text(encoding="utf-8")
        self.node_path.write_text(live_mid.replace(second_plain, second_plain.replace("通俗：", "通俗：外部并发补充·"), 1), encoding="utf-8")
        st = self._wait_existing_job(b1, info["job"])
        self.assertEqual(st["state"], "done", st)
        merged = self.node_path.read_text(encoding="utf-8")
        self.assertIn("AGENT_REWRITE", merged)
        self.assertIn("外部并发补充", merged)

        # Overlapping edit on the exact same plain line must abort and keep external version.
        cur_first_plain = next(ln for ln in merged.splitlines() if 'class="plain"' in ln)
        external_conflict_line = cur_first_plain.replace("通俗：", "通俗：EXTERNAL_CONFLICT·")
        conflict_flag = self.td / "conflict_agent_started.flag"
        fake_conflict = (
            "import json, pathlib, time\n"
            "pathlib.Path(%r).write_text('started', encoding='utf-8')\n" % str(conflict_flag) +
            "time.sleep(1.2)\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = t.replace(%r, %r, 1)\n" % (cur_first_plain, '<div class="plain">通俗：AGENT_CONFLICT</div>') +
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'冲突测试','resolvedIds':['q-conflict']}), encoding='utf-8')\n"
        )
        b2 = self._make_bridge(fake_conflict)
        rev_before = json.loads((self.src / "revisions.json").read_text(encoding="utf-8"))["nodes"][self.nid]["rev"]
        info = b2.start_rewrite({"confirmed": True, "questions": [{"id": "q-conflict", "kp": self.nid, "text": "并发冲突"}]})
        self._wait_flag(conflict_flag)
        live_mid = self.node_path.read_text(encoding="utf-8")
        self.assertIn(cur_first_plain, live_mid)
        self.node_path.write_text(live_mid.replace(cur_first_plain, external_conflict_line, 1), encoding="utf-8")
        st2 = self._wait_existing_job(b2, info["job"])
        self.assertEqual(st2["state"], "error", st2)
        self.assertEqual(st2["errorCode"], "content_conflict", st2)
        self.assertIn("EXTERNAL_CONFLICT", self.node_path.read_text(encoding="utf-8"))
        self.assertNotIn("AGENT_CONFLICT", self.node_path.read_text(encoding="utf-8"))
        rev_after = json.loads((self.src / "revisions.json").read_text(encoding="utf-8"))
        self.assertEqual(rev_after["nodes"][self.nid]["rev"], rev_before)
        self.assertNotIn("q-conflict", rev_after["resolved"])

    def _wait_flag(self, flag_path, timeout=15):
        """Synchronize with the staged agent process so concurrent live writes never race stage copy."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if flag_path.is_file():
                return
            time.sleep(0.02)
        self.fail("staged fake agent did not reach start flag within %ss" % timeout)

    def _wait_existing_job(self, b, jid):
        deadline = time.time() + 60
        while time.time() < deadline:
            st = dict(b.jobs[jid])
            if st["state"] != "running":
                return st
            time.sleep(0.1)
        self.fail("rewrite job timed out in test")

    def test_rev_rule_uses_global_max_and_only_changed_nodes(self):
        d = json.loads((self.src / "outline.json").read_text(encoding="utf-8"))
        all_ids = [c["id"] for p in d["pages"] for c in (p.get("children") or [])]
        other_id = next(x for x in all_ids if x != self.nid)
        rev_path = self.src / "revisions.json"
        rev_path.write_text(json.dumps({"nodes": {
            self.nid: {"rev": 2, "dimension": "旧", "note": "x"},
            other_id: {"rev": 9, "dimension": "其他节点最高版本", "note": "y"},
        }, "resolved": [], "scopes": []}, ensure_ascii=False), encoding="utf-8")
        fake = (
            "import json, pathlib, re\n"
            "p = pathlib.Path(%r)\n" % str(self.rel) +
            "t = p.read_text(encoding='utf-8')\n"
            "t = re.sub(r'(<div class=\"plain\">).*?(</div>)', r'\\g<1>通俗：rev 测试改写\\g<2>', t, count=1, flags=re.S)\n"
            "p.write_text(t, encoding='utf-8')\n"
            "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps({'dimension':'综合理解','note':'rev 测试','resolvedIds':['q-rev']}), encoding='utf-8')\n"
        )
        b = self._make_bridge(fake)
        st = self._run_and_wait(b, [{"id": "q-rev", "kp": self.nid, "text": "版本测试"}])
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(st["rev"], 10)
        revs = json.loads(rev_path.read_text(encoding="utf-8"))
        self.assertEqual(revs["nodes"][self.nid]["rev"], 10)
        self.assertEqual(revs["nodes"][other_id]["rev"], 9)

        # /apply on other_id (rev 9) must use global max (10) + 1 = 11, not 9 + 1.
        other_rel = tb.collect_nodes(json.loads((self.src / "outline.json").read_text(encoding="utf-8")))[other_id]
        other_orig = (self.src / other_rel).read_text(encoding="utf-8")
        import re as _re
        other_good = _re.sub(r'(<div class="plain">).*?(</div>)', r'\g<1>通俗：apply 版本规则验证\g<2>', other_orig, count=1, flags=_re.S)
        res = b.apply({"kp": other_id, "nodes": {other_id: other_good}, "rev": 0})
        self.assertEqual(res["rev"], 11)
        revs2 = json.loads(rev_path.read_text(encoding="utf-8"))
        self.assertEqual(revs2["nodes"][other_id]["rev"], 11)
        self.assertEqual(revs2["nodes"][self.nid]["rev"], 10)

    def test_agent_missing_and_busy_leave_no_stuck_jobs(self):
        b = tb.Bridge(self.src, self.out, 19991, "tok-test", agent_cmd=None)
        orig_resolve = tb.resolve_agent_cmd
        tb.resolve_agent_cmd = lambda *a, **k: (None, "模拟找不到 CLI")
        try:
            with self.assertRaises(tb.BridgeOpError):
                b.start_rewrite({"confirmed": True, "questions": [{"id": "q1", "kp": self.nid, "text": "x"}]})
            self.assertEqual(len(b.jobs), 0, "agent_missing must not leave a running job")
        finally:
            tb.resolve_agent_cmd = orig_resolve

        b.jobs["other"] = {"state": "running", "startedAt": time.time()}
        with self.assertRaises(RuntimeError):
            b.start_rewrite({"confirmed": True, "questions": [{"id": "q1", "kp": self.nid, "text": "x"}]})
        self.assertEqual(len(b.jobs), 1, "busy rejection must not insert extra jobs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
