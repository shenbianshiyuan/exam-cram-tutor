#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for the user-confirmed specification rules (stdlib unittest only)."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLE_SRC = ROOT / "examples" / "src"
sys.path.insert(0, str(SCRIPTS))

import build_tutorial as bt  # noqa: E402
import calc_weights as cw  # noqa: E402

PAST_OK = (
    '<div class="past-q"><div class="pq-src">真题 · 期末复习卷 · 选择</div><p class="pq-q">独有题干一</p>'
    '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
    '<p><span class="ans-key">答案：A</span></p><p>解析：略。</p></div></details></div>'
)
QUIZ_OK = (
    '<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span> 自测独有题干甲</div>'
    '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
    '<p><span class="ans-key">答案：B</span></p><p>解析：略。</p></div></details></div>'
    '<div class="quiz-item"><div class="quiz-q"><span class="qn">Q2</span> 自测独有题干乙</div>'
    '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
    '<p><span class="ans-key">答案：C</span></p><p>解析：略。</p></div></details></div>'
)


def make_body(filler_chars=220, with_terms=True):
    filler = "知" * filler_chars
    body = ""
    if with_terms:
        body += ('<div class="terms"><div class="term"><div class="term-hd"><span class="def">样例</span></div>'
                 '<div class="quote">教材原话样例</div><div class="sym">符号：无</div>'
                 '<div class="plain">用生活话点破这个名词的含义。</div></div></div>')
    body += '<p><strong>概念联系</strong>：%s。</p>' % filler
    body += '<p><strong>必记</strong>：</p><ol class="memlist"><li><span class="mem-tag">要点</span>记牢这一条核心结论即可拿分。</li></ol>'
    return body + PAST_OK + QUIZ_OK


class CalcWeightsTests(unittest.TestCase):
    def test_external_discount_scales_s_num_and_den_only_keeps_f(self):
        papers = [
            {"name": "2024 本校 A", "tag": "本校", "questions": [
                {"id": "1", "score": 50, "kp": "A"},
                {"id": "2", "score": 50, "kp": "B"},
            ]},
            {"name": "2023 本校 A", "tag": "本校", "questions": [
                {"id": "1", "score": 50, "kp": "A"},
                {"id": "2", "score": 50},  # unmapped 50 points still count in totalPts denominator
            ]},
            {"name": "2023 外校卷", "tag": "外部", "questions": [
                {"id": "1", "score": 100, "kp": "A"},
            ]},
        ]
        res = cw.compute(papers)
        rows = {r["kp"]: r for r in res["weights"]}
        # total scaled = 50 + 50 + 50 + 50 + 60 = 260
        self.assertAlmostEqual(res["totalPts"], 260.0)
        self.assertAlmostEqual(rows["A"]["scaledPts"], 160.0)
        self.assertAlmostEqual(rows["A"]["S"], 160.0 / 260.0)
        # External paper counts 1 full appearance in F (not 0.6)
        self.assertAlmostEqual(rows["A"]["F"], 1.0)
        self.assertAlmostEqual(rows["B"]["F"], 1.0 / 3.0)
        self.assertAlmostEqual(rows["B"]["S"], 50.0 / 260.0)
        self.assertAlmostEqual(rows["A"]["W"], 0.6 * (160.0 / 260.0) + 0.4 * 1.0)
        self.assertTrue(res["hasScores"])
        self.assertEqual(res["rawTotalPts"], 300.0)
        # Unmapped 50 points stay in totalPts but not in any share -> pie draws them as 其他
        self.assertAlmostEqual(sum(s["pts"] for s in res["shares"]), 210.0)
        self.assertAlmostEqual(sum(rows[k]["S"] for k in ("A", "B")), 210.0 / 260.0)

    def test_no_scores_falls_back_to_frequency_only_and_textbook_only_level_zero(self):
        papers = [
            {"name": "卷一", "questions": [{"id": "1", "kp": "A"}, {"id": "2", "kp": "B"}]},
            {"name": "外校卷二", "tag": "外校", "questions": [{"id": "1", "kp": "A"}]},
        ]
        res = cw.compute(papers, textbook_only=["C"])
        rows = {r["kp"]: r for r in res["weights"]}
        self.assertFalse(res["hasScores"])
        self.assertAlmostEqual(rows["A"]["F"], 1.0)
        self.assertAlmostEqual(rows["A"]["W"], rows["A"]["F"])
        self.assertAlmostEqual(rows["B"]["F"], 0.5)
        self.assertEqual(rows["C"]["level"], 0)

    def test_cli_outline_updates_only_tree_shares_and_keeps_modes(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            data = {"papers": [
                {"name": "2024 本校", "tag": "本校", "questions": [
                    {"id": "1", "score": 50, "kp": "kp-1-2"}, {"id": "2", "score": 50, "kp": "kp-2-1"}]},
                {"name": "2023 外校", "tag": "外部", "questions": [
                    {"id": "1", "score": 100, "kp": "kp-1-2"}, {"id": "2", "score": 100, "kp": "kp-9-9-dropped"}]},
            ], "textbookOnly": ["kp-9-9-dropped"]}
            ip = Path(td) / "in.json"
            ip.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            rep, mdp = Path(td) / "report.json", Path(td) / "weights.md"
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "calc_weights.py"), "--input", str(ip),
                 "--outline", str(src / "outline.json"), "--report", str(rep), "--md", str(mdp)],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads((src / "outline.json").read_text(encoding="utf-8"))
            share_ids = {s["kp"] for s in out["analysis"]["shares"]}
            self.assertEqual(share_ids, {"kp-1-2", "kp-2-1"})
            self.assertAlmostEqual(out["analysis"]["totalPts"], 220.0)
            self.assertTrue(mdp.is_file() and rep.is_file())
            modes = {n["id"]: n.get("mode") for p in out["pages"] for n in (p.get("children") or [])}
            self.assertEqual(modes["kp-1-1"], "skim")
            # Rebuilt example must remain 0-warning with filtered shares and updated totalPts
            self.assertEqual(bt.build(src, write=False)["warnings"], [])


class WordCountAndTeachingTests(unittest.TestCase):
    def test_word_count_scope_and_latex_rules(self):
        frag = (
            '<p>汉字abc def12 \\frac{1}{2}</p>'
            '<details class="proof"><p>证明里的汉字完全不计入</p></details>'
            '<svg viewBox="0 0 100 20"><text x="1" y="10">图中文字也不计入</text></svg>'
            '<div class="past-q"><p class="pq-q">真题题干不计入</p></div>'
            '<p>后面的概念联系也不计入</p>'
        )
        # 汉字=2; abc=1; def12=1; 1 and 2 inside braces=2; total = 6
        self.assertEqual(bt.count_kp_words(frag), 6)

    def test_omitted_terms_from_concept_link_is_clean(self):
        frag = make_body(filler_chars=215, with_terms=False)
        self.assertEqual(bt.fragment_hard_errors(frag, kind="node"), [])
        self.assertEqual(bt.fragment_teaching_warnings(frag, "node", "nodes/kp-x.html", mode="standard"), [])

    def test_term_inner_order_and_leading_intro_warn(self):
        bad_order = make_body(215, with_terms=True).replace(
            '<div class="quote">教材原话样例</div><div class="sym">符号：无</div>',
            '<div class="sym">符号：无</div><div class="quote">教材原话样例</div>', 1)
        w1 = bt.fragment_teaching_warnings(bad_order, "node", "nodes/kp-x.html", mode="standard")
        self.assertTrue(any("term-hd" in w for w in w1), w1)

        intro = '<p>今天我们先来讲一讲这一节的重点内容。</p>' + make_body(205, with_terms=True)
        w2 = bt.fragment_teaching_warnings(intro, "node", "nodes/kp-x.html", mode="standard")
        self.assertTrue(any("导语" in w or "开头" in w for w in w2), w2)

    def test_imitation_source_year_warns_but_clean_imitation_does_not(self):
        good = make_body(215, with_terms=False).replace("真题 · 期末复习卷 · 选择", "仿写 · 选择")
        self.assertEqual(bt.fragment_teaching_warnings(good, "node", "nodes/kp-x.html", mode="standard"), [])
        bad = good.replace("仿写 · 选择", "仿写 · 2023 期末 A 卷")
        w = bt.fragment_teaching_warnings(bad, "node", "nodes/kp-x.html", mode="standard")
        self.assertTrue(any("仿写" in x and "年份" in x for x in w), w)

    def test_ans_key_on_same_p_with_explanation_warns(self):
        bad = make_body(215, with_terms=False).replace(
            '<p><span class="ans-key">答案：A</span></p><p>解析：略。</p>',
            '<p><span class="ans-key">答案：A</span> 解析：略。</p>', 1)
        w = bt.fragment_teaching_warnings(bad, "node", "nodes/kp-x.html", mode="standard")
        self.assertTrue(any("同一个 <p>" in x or "另起" in x for x in w), w)


class HardGateAndExitCodeTests(unittest.TestCase):
    def _run_cli(self, src, out, strict=False):
        cmd = [sys.executable, "-B", str(SCRIPTS / "build_tutorial.py"), "--src", str(src), "--out", str(out)]
        if strict:
            cmd.append("--strict")
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")

    def test_hard_errors_fail_normal_build_rc1_without_writing_html(self):
        mutations = {
            "script": lambda t: t + '<script>alert(1)</script>',
            "onclick": lambda t: t.replace('class="past-q"', 'class="past-q" onclick="x()"', 1),
            "unclosed": lambda t: t + '<div class="unclosed">',
            "missing_ans_key": lambda t: t.replace('<span class="ans-key">', '<span class="ans">', 1),
            "data_answer_oob": lambda t: t.replace('data-answer="D"', 'data-answer="Z"', 1),
            "h3_forbidden": lambda t: t + '<h3>小标题</h3>',
            "bad_class": lambda t: t + '<div class="callout">提示</div>',
            "svg_foreignobject": lambda t: t.replace('</ol>', '</ol><svg viewBox="0 0 10 10"><foreignObject>bad</foreignObject></svg>', 1),
            "svg_onload": lambda t: t + '<svg viewBox="0 0 10 10" onload="alert(1)"></svg>',
        }
        target_rel = "nodes/kp-1-1.html"
        for name, fn in mutations.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as td:
                src = Path(td) / "src"
                shutil.copytree(EXAMPLE_SRC, src)
                fp = src / target_rel
                orig = fp.read_text(encoding="utf-8")
                fp.write_text(fn(orig), encoding="utf-8")
                out_html = Path(td) / "out.html"
                r = self._run_cli(src, out_html, strict=False)
                self.assertEqual(r.returncode, 1, "%s expected rc 1: %s" % (name, r.stdout + r.stderr))
                self.assertFalse(out_html.exists(), "%s must not write bad HTML" % name)
                with self.assertRaises(bt.BuildError):
                    bt.build(src, write=False)

    def test_teaching_warnings_normal_rc0_and_strict_rc2(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            # Inject imitation year warning only (pure teaching warning)
            fp = src / "nodes" / "kp-1-1.html"
            fp.write_text(fp.read_text(encoding="utf-8").replace(
                "真题 · 2024 期末 A 卷 · 选择（示例）", "仿写 · 2023 期末 A 卷"), encoding="utf-8")
            out1, out2 = Path(td) / "a.html", Path(td) / "b.html"
            rn = self._run_cli(src, out1, strict=False)
            self.assertEqual(rn.returncode, 0, rn.stdout + rn.stderr)
            self.assertTrue(out1.exists())
            rs = self._run_cli(src, out2, strict=True)
            self.assertEqual(rs.returncode, 2, rs.stdout + rs.stderr)

    def test_safe_svg_and_plain_example_pass(self):
        svg = ('<svg viewBox="0 0 200 40" width="200" height="40" role="img" aria-label="示意">'
               '<rect x="2" y="5" width="60" height="30" fill="var(--brand-soft)" stroke="var(--brand)"/>'
               '<circle cx="120" cy="20" r="10" fill="none" stroke="currentColor"/>'
               '<text x="140" y="24" font-size="12" fill="var(--ink)">结点</text></svg>')
        self.assertEqual(bt.fragment_hard_errors(make_body(215, False) + svg, kind="node"), [])

    def test_guide_cards_mock_and_totalpts_warnings(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            # 1. mock duplicates node past-q stem (ignoring punctuation)
            mp = src / "pages" / "mock.html"
            mt = mp.read_text(encoding="utf-8")
            dup_q = ('\n<div class="quiz-item" data-kp="kp-1-1"><div class="quiz-q"><span class="qn">12</span> '
                     '以下哪一项 不是 算法的特性！！？</div><details class="quiz-a"><summary>答案与解析</summary>'
                     '<div class="answer"><p><span class="ans-key">答案：D</span></p></div></details></div>\n')
            mp.write_text(mt.replace('<span class="qn">5</span>', '<span class="qn">50</span>') + dup_q, encoding="utf-8")
            # 2. cards too few in a group
            cp = src / "pages" / "cards.html"
            ct = cp.read_text(encoding="utf-8")
            first_grid_end = ct.index("</div>\n\n<h2>第 2 章")
            first_sec = ct[:first_grid_end]
            cards_only_one = re.sub(r'<div class="fc".*?</div></div>\n', lambda m: m.group(0) if "kp-1-1" in m.group(0) else "", first_sec, flags=re.S)
            cp.write_text(cards_only_one + ct[first_grid_end:], encoding="utf-8")
            # 3. guide with exam info table
            gp = src / "pages" / "guide.html"
            gp.write_text(gp.read_text(encoding="utf-8") + "<table><tr><td>考试日期</td></tr></table>", encoding="utf-8")
            # 4. totalPts smaller than sum of shares
            op = src / "outline.json"
            od = json.loads(op.read_text(encoding="utf-8"))
            od["analysis"]["totalPts"] = 10
            op.write_text(json.dumps(od, ensure_ascii=False), encoding="utf-8")

            w = bt.build(src, write=False)["warnings"]
            self.assertTrue(any("模拟卷题目与节点" in x for x in w), w)
            self.assertTrue(any("consecutive" in x for x in w), w)
            self.assertTrue(any("速记卡总数应为 12–60" in x for x in w), w)
            self.assertTrue(any("每章 2–6 张" in x for x in w), w)
            self.assertTrue(any("学习指南页只保留两个 .howto" in x for x in w), w)
            self.assertTrue(any("totalPts" in x and "smaller" in x for x in w), w)

    def test_template_multi_select_fallback_and_pie_coverage_code(self):
        tpl = (ROOT / "assets" / "template.html").read_text(encoding="utf-8")
        self.assertIn("answerSet.length > 1", tpl)
        self.assertIn("pie-other", tpl)
        self.assertIn("覆盖率", tpl)
        self.assertIn("ANALYSIS.totalPts", tpl)


class SSOTAndDocConsistencyTests(unittest.TestCase):
    def test_sync_check_passes_and_detects_tamper_in_temp_copy(self):
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "sync_rules.py"), "--check"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for rel in ("scripts/sync_rules.py", "references/writing-guide.md", "SKILL.md", "scripts/tutor_bridge.py"):
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, dst)
            chk = [sys.executable, "-B", str(root / "scripts" / "sync_rules.py"), "--check"]
            self.assertEqual(subprocess.run(chk, capture_output=True, text=True, encoding="utf-8").returncode, 0)
            sp = root / "SKILL.md"
            txt = sp.read_text(encoding="utf-8").replace("模拟卷页 `pages/mock.html`", "被篡改的模拟卷页", 1)
            sp.write_text(txt, encoding="utf-8")
            self.assertEqual(subprocess.run(chk, capture_output=True, text=True, encoding="utf-8").returncode, 1)
            fix = subprocess.run([sys.executable, "-B", str(root / "scripts" / "sync_rules.py")],
                                 capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(fix.returncode, 0, fix.stderr)
            self.assertEqual(subprocess.run(chk, capture_output=True, text=True, encoding="utf-8").returncode, 0)

    def test_html_components_samples_avoid_deprecated_classes_and_inline_ans(self):
        txt = (ROOT / "references" / "html-components.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```html\s*([\s\S]*?)```", txt)
        self.assertTrue(blocks)
        joined = "\n".join(blocks)
        for cls in ("callout", "card", "lead", "source", "pq-key"):
            self.assertNotIn('class="%s' % cls, joined)
            self.assertNotIn(' %s"' % cls, joined)
        self.assertNotRegex(joined, r'<p[^>]*>(?:(?!</p>)[\s\S])*?class="ans-key"(?:(?!</p>)[\s\S])*?解析(?:(?!</p>)[\s\S])*?</p>')

    def test_skill_step_table_order_and_mock_policy(self):
        txt = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| ([1-9]) \| \*\*([^*]+)\*\*", txt, flags=re.M)
        self.assertEqual(len(rows), 9, rows)
        steps = [int(n) for n, _ in rows]
        self.assertEqual(steps, list(range(1, 10)))
        titles = [t for _, t in rows]
        self.assertIn("材料盘点", titles[0])
        self.assertIn("学科分类", titles[1])
        self.assertIn("真题分析", titles[2])
        self.assertIn("学情评估", titles[3])
        self.assertIn("考点整合", titles[4])
        self.assertIn("建知识树", titles[5])
        self.assertIn("逐节点写内容", titles[6])
        self.assertIn("构建交付", titles[7])
        self.assertIn("提问", titles[8])
        self.assertIn("不单独承接「只要一张模拟卷", txt)

    def test_official_analysis_archive_files_are_not_placeholders(self):
        for md in (EXAMPLE_SRC / "analysis").glob("*.md"):
            t = md.read_text(encoding="utf-8")
            self.assertNotIn("示例演示占位", t, md.name)
            self.assertGreater(len(t), 150, md.name)


class ReleaseReadinessTests(unittest.TestCase):
    def test_all_scripts_python38_ast_compatible(self):
        import ast
        scripts = sorted((ROOT / "scripts").glob("*.py"))
        self.assertGreaterEqual(len(scripts), 6)
        for p in scripts:
            src = p.read_text(encoding="utf-8")
            try:
                ast.parse(src, filename=p.name, feature_version=(3, 8))
            except SyntaxError as e:
                self.fail("Python 3.8 syntax incompatible in %s: %s" % (p.name, e))

    def test_cli_json_output_works_under_cp1252_locale_env(self):
        import os, json
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        for script, args in [("install_skill.py", ["--list"]), ("tutor_bridge.py", ["--list-agents"])]:
            r = subprocess.run([sys.executable, "-B", str(SCRIPTS / script)] + args,
                               capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
            self.assertEqual(r.returncode, 0, script + ": " + r.stderr)
            data = json.loads(r.stdout)
            self.assertTrue(data)

    def test_example_has_no_unfilled_placeholder_phrase(self):
        for p in (EXAMPLE_SRC / "nodes").glob("*.html"):
            self.assertNotIn("待填", p.read_text(encoding="utf-8"), p.name)

    def test_third_party_license_files_and_gitignore(self):
        notice = ROOT / "THIRD_PARTY_NOTICES.md"
        lic = ROOT / "LICENSES" / "Apache-2.0.txt"
        self.assertTrue(notice.is_file(), "missing THIRD_PARTY_NOTICES.md")
        self.assertTrue(lic.is_file(), "missing LICENSES/Apache-2.0.txt")
        self.assertIn("Apache-2.0", notice.read_text(encoding="utf-8"))
        self.assertIn("MathJax", notice.read_text(encoding="utf-8"))
        lic_txt = lic.read_text(encoding="utf-8")
        self.assertIn("Apache License", lic_txt)
        self.assertIn("Version 2.0, January 2004", lic_txt)
        gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for pat in ("__pycache__/", ".ect-rewrite/", ".ect-bridge.json", "auth-session.json"):
            self.assertIn(pat, gi)

    def test_skill_progressive_disclosure_and_reference_links_exist(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        body = skill.split("---", 2)[2]
        # Progressive disclosure budget guard (SSOT quick rules block retained, bulky details on-demand)
        self.assertLess(len(body), 18000, "SKILL.md body grew too large again")
        for ref in ("references/writing-guide.md", "references/question-loop.md",
                    "references/cross-agent.md", "references/html-components.md",
                    "references/exam-analysis.md", "references/learner-assessment.md",
                    "references/material-intake.md", "references/subject-type.md"):
            self.assertIn(ref, skill)
            self.assertTrue((ROOT / ref).is_file(), ref)
        self.assertIn("## 六、主题配色与字号自定义", (ROOT / "references/writing-guide.md").read_text(encoding="utf-8"))
        self.assertIn("## 12. 生成时预检、登录命令与弹窗排障细则", (ROOT / "references/question-loop.md").read_text(encoding="utf-8"))

    def test_no_personal_machine_paths_or_workflow_missing(self):
        wf = ROOT / ".github" / "workflows" / "ci.yml"
        self.assertTrue(wf.is_file(), "missing GitHub Actions workflow")
        ci_txt = wf.read_text(encoding="utf-8")
        self.assertIn("ubuntu-latest", ci_txt)
        self.assertIn('          - os: ubuntu-22.04\n            python: "3.8"', ci_txt)
        self.assertIn('          - os: macos-15-intel\n            python: "3.12"', ci_txt)
        needle1 = "C:/Users/" + "huang"
        needle2 = "C:\\Users\\" + "huang"
        for folder in ("scripts", "references", "tests"):
            for p in (ROOT / folder).rglob("*"):
                if p.is_file() and p.suffix in (".py", ".md"):
                    txt = p.read_text(encoding="utf-8")
                    self.assertNotIn(needle1, txt, str(p))
                    self.assertNotIn(needle2, txt, str(p))


if __name__ == "__main__":
    unittest.main(verbosity=2)
