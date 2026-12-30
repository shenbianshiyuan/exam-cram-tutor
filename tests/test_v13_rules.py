#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for v1.3 teaching depth & knowledge-tree hierarchy rules (stdlib unittest only)."""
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
EXAMPLE_SRC = ROOT / "examples" / "src"
sys.path.insert(0, str(SCRIPTS))

import build_tutorial as bt  # noqa: E402
import subtree as st  # noqa: E402
import tutor_bridge as tb  # noqa: E402


class WordBudgetV13Tests(unittest.TestCase):
    def test_count_excludes_table_formula_proof_svg(self):
        frag = (
            "<p>汉字</p>"
            '<div class="formula fml">$$x^2$$<span class="formula-note">公式注释不计入</span></div>'
            "<table><tr><td>步骤表文字也不计入</td></tr></table>"
            '<details class="proof"><p>证明文字不计入</p></details>'
            '<svg viewBox="0 0 10 10"><text>图字不计</text></svg>'
            '<div class="past-q"><p class="pq-q">真题不计入</p></div>'
        )
        self.assertEqual(bt.count_kp_words(frag), 2)
        # Original formula / inline rule unchanged
        self.assertEqual(bt.count_kp_words(r"<p>汉字abc def12 \frac{1}{2}</p>"), 6)

    def test_default_min_only_and_custom_budgets(self):
        filler = "知" * 520
        frag = ('<p><strong>概念联系</strong>：%s。</p>'
                '<p><strong>必记</strong>：</p><ol class="memlist"><li><span class="mem-tag">要点</span>记住这一条核心结论即可拿分。</li></ol>'
                % filler) + (
            '<div class="past-q"><div class="pq-src">真题 · 期末复习卷</div><p class="pq-q">独有题干</p>'
            '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
            '<p><span class="ans-key">答案：A</span></p><p>解析：略。</p></div></details></div>'
            '<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span> 自测一</div>'
            '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
            '<p><span class="ans-key">答案：B</span></p><p>解析：略。</p></div></details></div>'
            '<div class="quiz-item"><div class="quiz-q"><span class="qn">Q2</span> 自测二</div>'
            '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
            '<p><span class="ans-key">答案：C</span></p><p>解析：略。</p></div></details></div>'
        )
        self.assertGreater(bt.count_kp_words(frag), 500)
        self.assertEqual(bt.fragment_teaching_warnings(frag, "node", "nodes/kp-x.html", mode="standard"), [])
        custom = bt.fragment_teaching_warnings(
            frag, "node", "nodes/kp-x.html", mode="standard", word_budgets={"standard": (200, 400)})
        self.assertTrue(any("超出 standard 上限 400 字" in w for w in custom), custom)

        short = frag.replace(filler, "知" * 30)
        w_short = bt.fragment_teaching_warnings(short, "node", "nodes/kp-x.html", mode="standard")
        self.assertTrue(any("低于 standard 下限 200" in w for w in w_short), w_short)
        w_skim = bt.fragment_teaching_warnings(short, "node", "nodes/kp-x.html", mode="skim")
        self.assertTrue(any("低于 skim 下限 80" in w for w in w_skim), w_skim)

    def test_outline_wordbudgets_override_and_invalid_config(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            op = src / "outline.json"
            od = json.loads(op.read_text(encoding="utf-8"))
            od["wordBudgets"] = {"standard": [200, 220]}  # kp-2-1 has 238 words
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")
            w = bt.build(src, write=False)["warnings"]
            self.assertTrue(any("超出 standard 上限 220" in x for x in w), w)
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "build_tutorial.py"), "--src", str(src),
                 "--out", str(Path(td) / "out.html"), "--strict"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

            od["wordBudgets"] = {"standard": [200, "bad"]}
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(bt.BuildError):
                bt.build(src, write=False)

    def test_long_node_with_svg_table_formula_passes_strict_cli(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            fp = src / "nodes" / "kp-2-1.html"
            orig = fp.read_text(encoding="utf-8")
            rest = orig[orig.find('<div class="past-q">'):]
            svg = ('<svg viewBox="0 0 240 50" width="240" height="50" role="img" aria-label="示意">'
                   '<rect x="2" y="5" width="100" height="36" fill="var(--brand-soft)" stroke="var(--brand)"/>'
                   '<text x="52" y="28" text-anchor="middle" font-size="12" fill="var(--ink)">字段</text></svg>')
            body = (
                '<p><strong>概念联系</strong>：' + ("解释原理与推导衔接的说明文字。" * 40) + '</p>'
                '<p><strong>必记</strong>：</p><ol class="memlist"><li><span class="mem-tag">要点</span>记住核心结论与适用条件。</li></ol>'
                + svg
                + '<table><thead><tr><th>步骤</th></tr></thead><tbody><tr><td>第一步先做地址切分</td></tr></tbody></table>'
                + '<div class="formula fml">$$a=b$$<span class="formula-note">公式注释</span></div>'
            )
            fp.write_text(body + rest, encoding="utf-8")
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "build_tutorial.py"), "--src", str(src),
                 "--out", str(Path(td) / "out.html"), "--strict"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("no warnings", r.stdout)


class SynthesisPrereqDroppedTests(unittest.TestCase):
    def _copy_src(self, td):
        src = Path(td) / "src"
        shutil.copytree(EXAMPLE_SRC, src)
        return src

    def test_synthesis_page_clean_and_warning_cases(self):
        with tempfile.TemporaryDirectory() as td:
            src = self._copy_src(td)
            svg = ('<svg viewBox="0 0 120 40" width="120" height="40" role="img" aria-label="链路">'
                   '<rect x="2" y="4" width="60" height="28" fill="var(--brand-soft)" stroke="var(--brand)"/></svg>')
            tbl = '<table><thead><tr><th>环节</th></tr></thead><tbody><tr><td>取指</td></tr></tbody></table>'
            sp = src / "pages" / "synthesis.html"
            sp.write_text("<h2>主线</h2>" + svg + tbl, encoding="utf-8")
            op = src / "outline.json"
            od = json.loads(op.read_text(encoding="utf-8"))
            od["pages"].insert(-2, {"id": "synthesis", "kind": "doc", "group": "串讲",
                                    "title": "跨章主链路与大题模板", "file": "pages/synthesis.html"})
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(bt.build(src, write=False)["warnings"], [])

            sp.write_text("<h2>主线</h2>" + svg, encoding="utf-8")  # missing table
            w = bt.build(src, write=False)["warnings"]
            self.assertTrue(any("跨章串讲页应同时包含" in x for x in w), w)

            quiz = ('<div class="quiz-item" data-kp="kp-1-1"><div class="quiz-q"><span class="qn">1</span> 串讲自测</div>'
                    '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
                    '<p><span class="ans-key">答案：A</span></p></div></details></div>')
            sp.write_text("<h2>主线</h2>" + svg + tbl + quiz, encoding="utf-8")
            w2 = bt.build(src, write=False)["warnings"]
            self.assertTrue(any("跨章串讲页不放 .quiz-item" in x for x in w2), w2)

    def test_node_prereq_links_tree_json_and_bad_ids(self):
        with tempfile.TemporaryDirectory() as td:
            src = self._copy_src(td)
            out_html = Path(td) / "out.html"
            bt.build(src, out_html)
            html = out_html.read_text(encoding="utf-8")
            self.assertIn('class="prereq-link" href="#kp-1-2-1"', html)
            self.assertRegex(html, r'"prereq":\s*\["kp-1-2-1"\]')
            self.assertIn("km-prereq-edge", html)

            op = src / "outline.json"
            od = json.loads(op.read_text(encoding="utf-8"))
            for p in od["pages"]:
                for n in p.get("children") or []:
                    if n["id"] == "kp-2-1":
                        n["prereq"] = ["kp-2-1", "kp-9-9-nope"]
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")
            w = bt.build(src, write=False)["warnings"]
            self.assertTrue(any("prereq must not reference itself" in x for x in w), w)
            self.assertTrue(any("unknown prereq id" in x and "kp-9-9-nope" in x for x in w), w)

    def test_dropped_note_optional_column(self):
        with tempfile.TemporaryDirectory() as td:
            src = self._copy_src(td)
            op = src / "outline.json"
            od = json.loads(op.read_text(encoding="utf-8"))
            self.assertTrue(od.get("dropped"))
            out1 = Path(td) / "no_note.html"
            bt.build(src, out1)
            self.assertNotIn("背景速览（了解即可）", out1.read_text(encoding="utf-8"))

            od["dropped"][0]["note"] = "一句通俗的背景速览解释"
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")
            out2 = Path(td) / "with_note.html"
            self.assertEqual(bt.build(src, out2)["warnings"], [])
            h = out2.read_text(encoding="utf-8")
            self.assertIn("背景速览（了解即可）", h)
            self.assertIn("一句通俗的背景速览解释", h)


class HierarchyAndSubtreeContextTests(unittest.TestCase):
    def test_flat_tree_warns_and_subtree_context_lists_relations(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            # Build a 12-node flat tree under one chapter -> flat warning
            op = src / "outline.json"
            od = json.loads(op.read_text(encoding="utf-8"))
            base_node = next(n for p in od["pages"] for n in (p.get("children") or []) if n["id"] == "kp-2-1")
            rel = base_node["file"]
            kids = []
            for i in range(1, 13):
                nid = "kp-1-%d" % i
                f = "nodes/%s.html" % nid
                shutil.copy2(str(src / rel), str(src / f))
                kids.append({"id": nid, "title": "平铺考点 %d" % i, "stars": 3, "importance": 2,
                             "mode": "standard", "file": f})
            od["pages"] = [
                {"id": "ch01", "kind": "chapter", "title": "第 1 章 · 测试", "group": "章节", "children": kids},
                {"id": "guide", "kind": "doc", "group": "开始", "title": "指南", "file": "pages/guide.html"},
            ]
            # Avoid scorePath warnings triggered by removed node ids
            od.pop("scorePath", None)
            od["analysis"] = {"papers": [], "shares": [], "totalPts": 0}
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")
            # scorePath removed but guide has data-score-axis -> allowed; mock/cards removed from pages too
            w = bt.build(src, write=False)["warnings"]
            self.assertTrue(any("知识树过于扁平" in x for x in w), w)

        _, outline = st.load_src(str(EXAMPLE_SRC))
        scope = st.cmd_scope(EXAMPLE_SRC, outline, "kp-1-2-2", 2, False)
        self.assertEqual(scope["kp"], "kp-1-2-2")
        ctx_by_id = {c["id"]: c["relation"] for c in scope["context"]}
        self.assertEqual(ctx_by_id.get("kp-1-2"), "parent")
        self.assertIn(ctx_by_id.get("kp-1-2-1"), ("sibling", "prereq"))

    def test_bridge_prompt_includes_readonly_context_and_allows_long_table_rewrite(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            out = Path(td) / "out.html"
            target_rel = "nodes/kp-1-2-2.html"
            target_fp = src / target_rel
            parent_fp = src / "nodes/kp-1-2.html"
            parent_orig = parent_fp.read_text(encoding="utf-8")

            fake = (
                "import json, pathlib, re\n"
                "p = pathlib.Path(%r)\n" % target_rel +
                "t = p.read_text(encoding='utf-8')\n"
                "t = re.sub(r'(<div class=\"plain\">)(.*?)(</div>)', "
                "lambda m: m.group(1) + m.group(2) + ('逐步补充原理解释与数值例子，让读者能独立复算。' * 18) + m.group(3), t, count=1, flags=re.S)\n"
                "t = t.replace('</ol>', '</ol><table><thead><tr><th>步骤</th></tr></thead><tbody><tr><td>中间推导表</td></tr></tbody></table>', 1)\n"
                "p.write_text(t, encoding='utf-8')\n"
                "pathlib.Path('.ect-rewrite/summary.json').write_text(json.dumps("
                "{'dimension':'推导过程','note':'补充推导步骤表','resolvedIds':['q-v13']}), encoding='utf-8')\n"
            )
            script = Path(td) / "fake_agent.py"
            script.write_text(fake, encoding="utf-8")
            agent_cmd = '"%s" "%s"' % (sys.executable, script)
            b = tb.Bridge(src, out, 0, "tok-test", agent_cmd=agent_cmd, agent_timeout=60)
            b.build()
            info = b.start_rewrite({"confirmed": True, "questions": [{"id": "q-v13", "kp": "kp-1-2-2", "type": "为什么这样做", "text": "过程太简略"}]})
            jid = info["job"]
            deadline = time.time() + 90
            st_job = None
            while time.time() < deadline:
                st_job = dict(b.jobs[jid])
                if st_job["state"] != "running":
                    break
                time.sleep(0.1)
            self.assertIsNotNone(st_job)
            self.assertEqual(st_job["state"], "done", st_job)

            prompt = (src / ".ect-rewrite" / "prompt.md").read_text(encoding="utf-8")
            self.assertIn("只读上下文节点（仅供对齐术语与衔接，禁止修改这些文件）", prompt)
            self.assertIn("nodes/kp-1-2.html", prompt)
            self.assertNotIn("200–300 字", prompt)
            self.assertNotIn("skim ≤150", prompt)

            new_target = target_fp.read_text(encoding="utf-8")
            self.assertIn("中间推导表", new_target)
            self.assertGreater(bt.count_kp_words(new_target), 420)
            # Read-only context node itself was not rewritten in live src
            self.assertEqual(parent_fp.read_text(encoding="utf-8"), parent_orig)


if __name__ == "__main__":
    unittest.main(verbosity=2)
