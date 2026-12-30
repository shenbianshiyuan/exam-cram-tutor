#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for v1.4 explanation-depth standards and formula control-char guard (stdlib unittest only)."""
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


def make_good_node():
    return (
        '<div class="terms"><div class="term">'
        '<div class="term-hd"><span class="def">补码</span></div>'
        '<div class="quote">带符号整数的机器码，正数同原码，负数在原码数值位取反末位加 1。</div>'
        '<div class="sym">符号：<span class="fml">$[x]_{补}=2^n+x$</span>（$n$ 为位宽，模 $2^n$）</div>'
        '<div class="plain">通俗：把负数写成循环计数里的正数，好让减法共用加法器。例：8 位下 $-1$ 写作 $11111101$。</div>'
        '</div></div>'
        '<p><strong>概念联系</strong>：CPU 只想造一套加法器，补码借模 $2^n$ 把负数改写成正数，于是 $a-b$ 与 $a+(2^n-b)$ 等价。'
        '承接前节的位宽概念：位数固定后模就固定，可表示范围也固定。易混点是同一串机器数按补码或无符号读出的值不同。'
        '这里的「钟表循环」只是类比，钟表模 12 而寄存器模 $2^n$，且溢出含义不同。</p>'
        '<p><strong>必记</strong>：</p>'
        '<ol class="memlist">'
        '<li><span class="mem-tag">公式</span>$n$ 位补码范围 $[-2^{n-1},2^{n-1}-1]$（前提：按补码解释）。</li>'
        '<li><span class="mem-tag">易错</span>$-2^{n-1}$ 没有对应正数，求补码再求补会溢出回自身。</li>'
        '<li><span class="mem-tag">边界</span>若按无符号解释，同一机器数范围变为 $[0,2^n-1]$。</li>'
        '<li><span class="mem-tag">思路</span>先确认解释口径，再用最小整数代入验算。</li>'
        '</ol>'
        '<div class="formula fml">$$a-b \\equiv a+(2^n-b) \\pmod{2^n}$$'
        '<span class="formula-note">$n$ 位寄存器自动丢弃高位，等价于对 $2^n$ 取模</span></div>'
        '<ol class="steps"><li><strong>具体算例</strong>：8 位模 $2^8=256$，求 $5-3$；把 $-3$ 写成 $256-3=253$。</li>'
        '<li><strong>为什么</strong>：$5+253=258$，丢弃高位 $256$ 后剩 $2$，正是 $5-3$。</li>'
        '<li><strong>怎么验</strong>：$11111101$ 按补码读是 $-3$，零扩展会错成 $253$，故负数扩展要补符号位 $1$。</li></ol>'
        '<div class="past-q"><div class="pq-src">真题 · 期末复习卷 · 选择</div>'
        '<p class="pq-q">8 位补码 $11111101$ 表示多少？</p>'
        '<ol class="q-opts" data-answer="B"><li>253</li><li>-3</li><li>-2</li><li>125</li></ol>'
        '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
        '<p><span class="ans-key">答案：B</span></p><p>解析：按补码解释，$253-256=-3$。</p></div></details></div>'
        '<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span><span class="badge soft">填空</span> 8 位补码范围是____。</div>'
        '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
        '<p><span class="ans-key">答案：[-128, 127]</span></p><p>解析：代入 $n=8$ 即得。</p></div></details></div>'
        '<div class="quiz-item"><div class="quiz-q"><span class="qn">Q2</span><span class="badge warm">变式</span> 16 位 $FFFFH$ 按无符号是多少？</div>'
        '<details class="quiz-a"><summary>答案与解析</summary><div class="answer">'
        '<p><span class="ans-key">答案：65535</span></p><p>解析：按无符号解释为 $2^{16}-1$。</p></div></details></div>'
    )


class FormulaControlCharGuardTests(unittest.TestCase):
    def test_control_chars_in_math_are_hard_errors(self):
        for good, bad in ((r"\frac{1}{2}", "\x0crac{1}{2}"), (r"\times", "\times")):
            corrupted = make_good_node() + '<p><span class="fml">$%s$</span></p>' % bad
            spans = [m.group(1) if m.group(1) is not None else m.group(2)
                     for m in re.finditer(r"\$\$([\s\S]*?)\$\$|\$([^$\n]+?)\$", corrupted)]
            self.assertTrue(any(any(ord(c) < 32 and c not in "\n\r" for c in t) for t in spans), good)
            errs = bt.fragment_hard_errors(corrupted, "node")
            self.assertTrue(any("控制字符" in e for e in errs), (good, errs))
            # Both good and bad forms are syntax-valid LaTeX strings; only control chars fail
            self.assertEqual(bt.fragment_hard_errors(make_good_node() + '<p><span class="fml">$%s$</span></p>' % good, "node"), [])

    def test_standard_latex_passes(self):
        frag = make_good_node()
        self.assertEqual(bt.fragment_hard_errors(frag, "node"), [])
        self.assertEqual(bt.fragment_teaching_warnings(frag, "node", "nodes/kp-x.html"), [])

    def test_build_raises_on_corrupted_formula(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, dst)
            target = sorted((dst / "nodes").glob("*.html"))[0]
            target.write_text(target.read_text(encoding="utf-8") + '<p><span class="fml">$\x0crac{1}{2}$</span></p>',
                              encoding="utf-8")
            with self.assertRaises(bt.BuildError) as ctx:
                bt.build(dst, Path(td) / "out.html", write=True, no_bridge=True)
            self.assertIn("控制字符", str(ctx.exception))


class ExplanationStandardTests(unittest.TestCase):
    def test_skipped_reason_words_warn_only_in_teaching_section(self):
        frag = make_good_node().replace("于是 $a-b$ 与", "显然 $a-b$ 与", 1)
        warns = bt.fragment_teaching_warnings(frag, "node", "nodes/kp-x.html")
        self.assertTrue(any("显然" in w and "讲解段" in w for w in warns), warns)
        # Same word inside a past-q solution must not trigger the teaching warning
        ok = make_good_node().replace("按补码解释，$253-256=-3$。", "显然按补码解释，$253-256=-3$。", 1)
        self.assertEqual(bt.fragment_teaching_warnings(ok, "node", "nodes/kp-x.html"), [])
        # Document pages are not subject to node teaching warnings
        self.assertEqual(bt.fragment_teaching_warnings(frag, "docs", "pages/synthesis.html"), [])

    def test_ssot_contains_six_elements_and_checklist(self):
        guide = (ROOT / "references" / "writing-guide.md").read_text(encoding="utf-8")
        for needle in ("讲解透彻度六要素", "§2.4", "送出前 10 条自检", "类比在哪里不成立",
                       "易错", "边界", "3–6 句机制主线", "图表与正文互相自洽"):
            self.assertIn(needle, guide)
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        bridge = (SCRIPTS / "tutor_bridge.py").read_text(encoding="utf-8")
        self.assertIn("讲解透彻度六要素", skill)
        self.assertIn("讲解正文按六要素写透", bridge)
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "sync_rules.py"), "--check"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_question_rules_untouched(self):
        guide = (ROOT / "references" / "writing-guide.md").read_text(encoding="utf-8")
        self.assertIn("不得静默改动任何既有真题的题干", guide)
        self.assertIn("保留原节点里仍然正确的内容与真实真题来源", guide)
        self.assertIn("至少 1 道只改一个条件的变式", guide)

    def test_v14_full_strict_build(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, dst)
            (dst / "nodes" / "kp-1-1-1.html").write_text(make_good_node(), encoding="utf-8")
            out = Path(td) / "out.html"
            r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "build_tutorial.py"),
                                "--src", str(dst), "--out", str(out), "--strict", "--no-bridge"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("no warnings", r.stdout)


if __name__ == "__main__":
    unittest.main()
