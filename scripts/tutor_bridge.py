#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local agent bridge for exam-cram-tutor.

Run it while studying on your own computer; it rebuilds the tutorial HTML with
bridge config injected and serves on 127.0.0.1 with a random X-Bridge-Token:

    python scripts/tutor_bridge.py --src <src dir> [--out <tutorial.html>] [--port 8765]
                                  [--agent-cmd "<local agent command>"]

How "更新教材" works:
    1. The page pings /ping with its token. If unreachable (or the HTML has no
       bridge config at all, e.g. it was shared with someone else), the page only
       says "当前是分享状态：未接入本机 agent，无法更新教材". Nothing is exported
       or sent to a browser-side model.
    2. When reachable, the page POSTs the open questions to /rewrite. The bridge
       groups them by node, collects each questioned node + descendants down to
       rewriteDepth generations, writes a self-contained prompt, and runs your
       LOCAL AGENT CLI in an isolated temp copy of src/. It then validates staged
       nodes, three-way merges changed allowed nodes into live src/, applies
       resolvedIds / skim mode upgrades, bumps revisions.json, rebuilds the HTML,
       and the page reloads itself.

Endpoints (all except OPTIONS require X-Bridge-Token):
    GET  /ping            -> {"ok": true, "course": "...", "agentReady": true, ...}
    POST /rewrite         -> {"questions": [{"id","kp","type","text"}, ...]}
                             returns 202 {"ok": true, "job": "<id>"}
    GET  /job?id=<id>     -> {"ok": true, "state": "running"|"done"|"error", ...}
    POST /apply           -> manual write-back of already-rewritten node HTML
                             {"kp": "...", "rev": 2, "nodes": {"<kp>": "<html>"},
                              "resolved": [...], "dimension": "", "note": ""}

Only the Python standard library is used.
"""
import argparse
import glob
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
import difflib
import urllib.request
import html as html_mod
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import subtree  # noqa: E402  (same scripts/ directory)
import build_tutorial  # noqa: E402  (same scripts/ directory)
import agent_profiles as ap_reg  # noqa: E402  (same scripts/ directory)

BUILD = HERE / "build_tutorial.py"
MAX_BODY = 3 * 1024 * 1024
WORK_DIRNAME = ".ect-rewrite"

FORBIDDEN_RE = re.compile(
    r"<\s*(script|style|iframe|object|embed|html|head|body|link|meta|form)\b|\son\w+\s*=", re.I)
# Shared with build_tutorial.py so node whitelist never drifts between build and bridge.
NODE_FORBIDDEN_TAG_RE = re.compile(r"<\s*(h[123]|a|button|img)\b", re.I)
ALLOWED_NODE_CLASSES = build_tutorial.NODE_ALLOWED_CLASSES

DIMENSIONS = "符号记号 / 定义术语 / 前置知识 / 推导过程 / 例子类比 / 考法题型 / 记忆口诀 / 答题模板 / 综合理解"

# SSOT:AGENT_RULES:START
AGENT_PROMPT_RULES = r"""你是「可进化的交互式大学生期末速成教材」的执行 agent，正在用户的本机直接改写教程的 HTML 片段文件。

## 硬性边界
- 只许修改任务下方明确列出的、位于当前工作目录 `nodes/` 下的片段文件，以及末尾指定的总结文件（`.ect-rewrite/summary.json`）；不要新建别的教程文件，不要改 `outline.json` 或 `pages/`。
- 只用当前环境自带的文件读取、编辑或补丁工具（如 Read/Edit/Write、edit/write/patch 或你的原生补丁工具）完成读写；严禁运行构建脚本、测试或 Python，不要联网。仅当你的环境只能通过补丁方式修改文件时，可对列出的 `nodes/*.html` 执行补丁编辑；除此之外不要执行任何 Shell 命令。
- 每个 `nodes/*.html` 文件的内容就是该知识点 `.kp-body` 里的完整 HTML（不要包含外层 `<div class="kp-body">` 或标题头，标题由构建脚本生成）。

## 改写规则（先解决疑问，再保持结构）
1. 读者原话里的疑问是第一优先级，但**必须在第 9 条的四段式框架内正面回答**（可自然引用读者原话）：疑问指向哪个名词 / 定义 / 符号，就在该 `.term` 的 `.quote` / `.sym` / `.plain` 里回答；指向推导 / 考法 / 思路，就在「概念联系」或「必记」对应条目里回答。不要另起「先从你的疑问说起」导语段，不要复述问题背景，也不要打乱四段式顺序。
2. 三块结构一块不能少，顺序固定：① 知识点正文（四段式）→ ② 真题及讲解（1–2 个 `<div class="past-q">`）→ ③ 自测题（按该节点 `mode`：`skim` 1–2 / `standard` 2–3 / `deep` 3–4 个 `<div class="quiz-item">`）。三块都要在。
3. 保留原节点里仍然正确的内容与真实真题来源（`.pq-src` 真题只写材料里真实的年份卷别，没年份就不写年份，如 `真题 · 2024 期末 A 卷 · 选择` 或 `真题 · 期末复习卷 · 选择`；仿写统一写 `仿写 · 题型`，**严禁给仿写编造年份、学校或 A/B 卷别**）。范围里的节点之间要彼此呼应、不重复；写 `.terms` 前先读本节点及前序节点的现有片段，凡前文已解释过的概念直接复用名称，不再重复 `.term` 块；**若本节已没有任何首次出现的专有名词（零新名词），直接整体省略 `<div class="terms">`，从「概念联系」段开始写，不留空框**；命名定理与命名公式放「必记」不进 `.terms`。
4. 白名单 class：`def, quote, usage, sym, plain, term, term-hd, qline, clause, qformula, memlist, mem-tag, fml, formula, formula-note, terms, theorem, proof, proof-body, steps, grid2, past-q, pq-src, pq-q, quiz-item, quiz-q, qn, quiz-a, answer, ans-key, q-opts, badge, soft, warm`。普通 HTML 标签可用 `p, ul, ol, li, table, thead, tbody, tr, th, td, code, pre, strong, mark, sub, sup, br, span, div, details, summary`。图示可在 `.plain` 内或其后放简洁内联 `<svg>`：只许用 `svg, g, path, circle, ellipse, rect, line, polyline, polygon, text, tspan` 标签与基础图形/文字属性（`viewBox, width, height, x, y, cx, cy, r, rx, ry, x1, y1, x2, y2, dx, dy, points, d, fill, stroke, stroke-width, stroke-linecap, stroke-linejoin, stroke-dasharray, transform, text-anchor, font-size` 等），SVG 内禁 `style`/`class`/`href` 属性与 `foreignObject/image/use/script/a`，颜色用 `var(--brand)`、`var(--ink)`、`var(--muted)` 或 `currentColor` 不写死黑白。禁止：`lead, callout, card, source, pq-key, h1, h2, h3, script, style, iframe, img, a, button`、任何 `on*=` 事件属性与外部链接资源。公式统一用标准 LaTeX（内置 MathJax 离线渲染）：行内 `$...$`、独立 `<div class="formula">$$...$$<span class="formula-note">注释</span></div>`，用 `\frac{}{}`、`\sum_{...}^{...}`、`\binom{n}{k}`，不要套 `<code>` 或拿 sub/sup 拼复杂公式。
5. 作答交互依赖选项写法：选择题/判断题的选项必须单独写成 `<ol class="q-opts" data-answer="正确字母">`，每个选项一个 `<li>`（不手写字母；多选写 `data-multi="1"` 且 `data-answer="AC"`；判断写「正确 / 错误」两项）。题干里不要重复 A/B/C/D。非选择题（填空/简答/计算/证明）不要写 `.q-opts`（页面只给一个「答案解析」按钮）。
6. 真题块写法：`<div class="past-q"><div class="pq-src">来源</div><p class="pq-q">题干</p>（可带 ol.q-opts）<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：…</span></p><p>解析：…</p><p><strong>采分点</strong>：…</p></div></details></div>`；每题讲解 40–120 字。**真题与自测答案格式必须完全一致**：`details.quiz-a` + `div.answer` + `span.ans-key`，`.ans-key` 只包简短最终答案并**独占一个 `<p>`**，解析另起 `<p>解析：…</p>`（严禁把解析文字塞进 `.ans-key` 或跟在它后面的同一 `<p>` 里），不用旧 `pq-key`/`pq-a`。
7. 自测块写法：`<div class="quiz-item"><div class="quiz-q"><span class="qn">Q1</span><span class="badge soft">题型</span> 题干</div>（可带 ol.q-opts）<details class="quiz-a"><summary>答案与解析</summary><div class="answer"><p><span class="ans-key">答案：…</span></p><p>解析：…</p></div></details></div>`，题号 Q1 起连续编号；解析写到学生看完能自己订正。
8. 篇幅与字数口径：知识点主体 `skim ≤150` / `standard 200–300` / `deep 300–420` 字。机器统计范围为首个顶层 `.past-q` 之前的正文（名词块含标题/原话/符号/`.plain` 例子文字 + 概念联系 + 必记清单），排除真题、自测、`<details class="proof">` 与整个 `<svg>`；去 LaTeX `\命令` 后汉字逐字计 1、连续英文/数字串计 1。超区间会产生构建警告并导致提交失败。不要写「本节只考几分」「先自测再看」之类废话导语。
9. 零基础要求与固定四段式：不用「显然」「同理可得」，口吻直接对读者说「你」。顺序严格为：① `<div class="terms">`（有新名词才写，一个首次出现的名词一个 `<div class="term">`，块内固定四行 `<div class="term-hd"><span class="def">名词</span></div>` → `<div class="quote">源教材原话</div>` → `<div class="sym">符号：<span class="fml">$...$</span></div>` → `<div class="plain">…</div>`；原话前不加「教材：」、不包外层「」引号、逐字照抄不润色，教材未单列定义用 `<div class="quote usage">` 如实写上下文用法与页码出处，严禁伪造原话；含 (a)(b) 条款、长公式、多句定义用 `.clause` / `.qformula` / `.qline` 分行）→ ② `<p><strong>概念联系</strong>：…</p>`（1–3 句串起名词关系；**若读者缺前置知识，把衔接解释自然融入这里，不加前置补丁块或节点开头段落**）→ ③ `<p><strong>必记</strong>：</p>` + `<ol class="memlist">`（每条 `<li>` 只放一个公式 / 一个定理 / 一条要点 / 一条思路，开头 `<span class="mem-tag">…</span>`，STEM 用「公式 / 定理 / 思路」，人文用「要点 / 口诀 / 模板 / 思路」，不把多个公式用分号塞一条）→ ④ 定理旁紧随定理句放 `<div class="theorem">…<details class="proof"><summary>证明</summary><div class="proof-body">…</div></details></div>`。`.plain` 先一句大白话（≤25 字）点破，再按名词特点**按需**加「例：…」一般例子或内联 SVG 图示（图示好表达就画图，复杂抽象名词就举一个典型例子，不强制都加）。定义用 `<span class="def">`，公式用 `<span class="fml">` 或 `<div class="formula fml">`，分色不套嵌。
10. 内容留存硬约束：不得静默改动任何既有真题的题干 `.pq-q`、来源 `.pq-src`、选项文本与顺序、`data-answer` / `data-multi`，也不得静默改动自测题的题号、题干、选项与 `.ans-key` 答案键；题数不能增删（唯一例外：桥接在任务下方明确列出的 `skim → standard` mode 升级节点允许在自测末尾追加新 `.quiz-item` 以达到 2–3 题，但原有自测仍须按原顺序原内容保留）。若确需按疑问换掉或重出某一道题，必须：① 保持该题总数不变；② 在 `summary.json` 的 `replacedItems` 中显式列出替换位置（格式为「节点id:past#序号」或「节点id:quiz#序号」，如 `["kp-1-1:past#1", "kp-1-1:quiz#2"]`）；③ 在 `note` 里说明替换原因。未声明的题目/答案一旦变化会被拒绝提交并丢弃改动。
"""
# SSOT:AGENT_RULES:END


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def collect_nodes(outline):
    """id -> fragment path (relative to src) for every knowledge-point node."""
    out = {}

    def walk(children):
        for n in children or []:
            if isinstance(n, dict) and n.get("id") and n.get("file"):
                out[str(n["id"])] = str(n["file"])
            if isinstance(n, dict):
                walk(n.get("children") or [])

    for p in outline.get("pages") or []:
        if isinstance(p, dict):
            walk(p.get("children") or [])
    return out


def sanitize_html(html):
    t = str(html or "")
    t = re.sub(r"<\s*(script|style|iframe|object|embed|link|meta|form)[\s\S]*?<\s*/\s*\1\s*>", "", t, flags=re.I)
    t = re.sub(r"<\s*(script|style|iframe|object|embed|link|meta|form)\b[^>]*>", "", t, flags=re.I)
    t = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", t, flags=re.I)
    t = re.sub(r"(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2", r'\1="#"', t, flags=re.I)
    return t.strip()


_VOID_TAGS = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "param", "source", "track", "wbr"}


def _norm_fragment_text(s):
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    return re.sub(r"\s+", " ", html_mod.unescape(s)).strip()


class _ClassTextParser(HTMLParser):
    """Extract inner text of elements carrying `cls`, tolerating nested inline tags (<span class="fml">…)."""

    def __init__(self, cls, tag=None):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.cls = cls
        self.tag = tag
        self.stack = []          # list of (tag, is_root) for open tags while capturing
        self.capturing = False
        self.parts = []
        self.found = ""

    def handle_starttag(self, tag, attrs):
        ad = dict(attrs)
        if not self.capturing:
            if (self.tag is None or tag == self.tag) and self.cls in (ad.get("class") or "").split():
                self.capturing = True
                self.stack = [(tag, True)]
            return
        if tag not in _VOID_TAGS:
            self.stack.append((tag, False))

    def handle_startendtag(self, tag, attrs):
        return

    def handle_endtag(self, tag):
        if not self.capturing:
            return
        # pop up to the matching open tag; tolerate slightly malformed inline nesting
        match_idx = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                match_idx = i
                break
        if match_idx is None:
            return
        root_closed = self.stack[match_idx][1]
        del self.stack[match_idx:]
        if root_closed or not self.stack:
            self.found = re.sub(r"\s+", " ", "".join(self.parts)).strip()
            self.capturing = False
            self.stack = []
            self.parts = []

    def handle_data(self, data):
        if self.capturing:
            self.parts.append(data)


def _class_text(block, cls, tag=None):
    p = _ClassTextParser(cls, tag=tag)
    p.feed(block or "")
    p.close()
    if p.capturing:
        return re.sub(r"\s+", " ", "".join(p.parts)).strip()
    return p.found


def _tagged_text(block, tag, cls):
    return _class_text(block, cls, tag=tag)


def _answer_key_text(block):
    """Return raw answer-key text from unified ans-key, legacy pq-key, or legacy pq-a."""
    txt = _class_text(block, "ans-key")
    if txt:
        return txt
    txt = _class_text(block, "pq-key")
    if txt:
        return txt
    return _class_text(block, "pq-a")


def _norm_answer_key(s):
    s = re.sub(r"\s+", " ", html_mod.unescape(str(s or ""))).strip()
    return re.sub(r"^答案\s*[:：]\s*", "", s).strip()


def _opts_signature(block):
    out = []
    for m in re.finditer(r'<ol\b[^>]*class="[^"]*\bq-opts\b[^"]*"[^>]*>([\s\S]*?)</ol\s*>', block, re.I):
        head = m.group(0).split(">", 1)[0]
        ans = re.search(r'\bdata-answer="([^"]*)"', head, re.I)
        multi = re.search(r'\bdata-multi="([^"]*)"', head, re.I)
        opts = [_norm_fragment_text(x) for x in re.findall(r'<li\b[^>]*>([\s\S]*?)</li\s*>', m.group(1), re.I)]
        out.append({"answer": (ans.group(1).strip() if ans else ""),
                    "multi": (multi.group(1).strip() if multi else ""),
                    "options": opts})
    return out


class _DivBlockParser(HTMLParser):
    """Extract top-level <div class="..."> blocks with correct nesting."""

    def __init__(self, cls):
        super().__init__(convert_charrefs=False)
        self.cls = cls
        self.depth = 0
        self.capturing = False
        self.buf = []
        self.blocks = []

    def handle_starttag(self, tag, attrs):
        if not self.capturing and tag == "div" and self.cls in (dict(attrs).get("class") or "").split():
            self.capturing = True
            self.depth = 1
            self.buf = [self.get_starttag_text()]
        elif self.capturing:
            self.buf.append(self.get_starttag_text())
            if tag not in _VOID_TAGS:
                self.depth += 1

    def handle_startendtag(self, tag, attrs):
        if self.capturing:
            self.buf.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if not self.capturing:
            return
        self.buf.append("</%s>" % tag)
        self.depth -= 1
        if self.depth <= 0:
            self.blocks.append("".join(self.buf))
            self.capturing = False
            self.depth = 0

    def handle_data(self, data):
        if self.capturing:
            self.buf.append(data)

    def handle_entityref(self, name):
        if self.capturing:
            self.buf.append("&%s;" % name)

    def handle_charref(self, name):
        if self.capturing:
            self.buf.append("&#%s;" % name)


def _div_blocks(fragment, cls):
    p = _DivBlockParser(cls)
    p.feed(fragment or "")
    p.close()
    return p.blocks


def content_fingerprint(fragment):
    """Stable fingerprint of existing questions/answers that must not silently drift."""
    past, quiz = [], []
    for b in _div_blocks(fragment, "past-q"):
        past.append({
            "src": _tagged_text(b, "div", "pq-src"),
            "q": _tagged_text(b, "p", "pq-q") or _tagged_text(b, "div", "pq-q"),
            "opts": _opts_signature(b),
            "ans": _norm_answer_key(_answer_key_text(b)),
        })
    for b in _div_blocks(fragment, "quiz-item"):
        quiz.append({
            "qn": _tagged_text(b, "span", "qn"),
            "q": _tagged_text(b, "div", "quiz-q"),
            "opts": _opts_signature(b),
            "ans": _norm_answer_key(_answer_key_text(b)),
        })
    return {"past": past, "quiz": quiz}


def _declared_replacements(declared, node_id=""):
    """Parse explicit replacement declarations like ['kp-1-1:past#1', 'kp-1-1:quiz#2']."""
    out = {"past": set(), "quiz": set()}
    if isinstance(declared, (list, tuple)):
        for item in declared:
            s = str(item).strip()
            if ":" in s:
                nid, s = s.split(":", 1)
                if node_id and nid.strip() != node_id:
                    continue
            m = re.match(r"^\s*(past-q|past|quiz)\s*#\s*(\d+)\s*$", s, re.I)
            if m:
                kind = "past" if m.group(1).lower().startswith("past") else "quiz"
                out[kind].add(int(m.group(2)))
    return out


def check_content_retention(old_fragment, new_fragment, declared=None, node_id="", allow_quiz_growth=False):
    """Return human-readable diffs for silent changes to existing questions/answers.

    allow_quiz_growth is only used by the bridge's explicit skim -> standard upgrade:
    existing self-tests must stay unchanged at the same positions, but new self-tests
    may be appended at the end to reach the target mode's required count.
    """
    a, b = content_fingerprint(old_fragment), content_fingerprint(new_fragment)
    allow = _declared_replacements(declared, node_id)
    diffs = []
    prefix = (node_id + ": ") if node_id else ""
    for kind, label in (("past", "真题"), ("quiz", "自测")):
        old_list, new_list = a[kind], b[kind]
        grow_ok = kind == "quiz" and allow_quiz_growth and len(new_list) >= len(old_list)
        if len(old_list) != len(new_list) and not grow_ok:
            diffs.append("%s%s数量由 %d 变为 %d（禁止静默增删题）" % (prefix, label, len(old_list), len(new_list)))
            continue
        for i, (o, n) in enumerate(zip(old_list, new_list), 1):
            if i in allow[kind]:
                continue
            if o.get("q") != n.get("q"):
                diffs.append("%s%s #%d 题干变化" % (prefix, label, i))
            if o.get("src") != n.get("src"):
                diffs.append("%s%s #%d 来源变化" % (prefix, label, i))
            if o.get("qn") != n.get("qn"):
                diffs.append("%s自测 #%d 题号变化" % (prefix, i))
            if o.get("ans") != n.get("ans"):
                diffs.append("%s%s #%d 答案键变化（%r -> %r）" % (
                    prefix, label, i, o.get("ans", "")[:40], n.get("ans", "")[:40]))
            if len(o["opts"]) != len(n["opts"]):
                diffs.append("%s%s #%d 选项组数量变化" % (prefix, label, i))
            for j, (oo, nn) in enumerate(zip(o["opts"], n["opts"]), 1):
                if oo["answer"] != nn["answer"]:
                    diffs.append("%s%s #%d 选项组 #%d 的 data-answer 从 %r 变为 %r" % (
                        prefix, label, i, j, oo["answer"], nn["answer"]))
                elif oo["multi"] != nn["multi"]:
                    diffs.append("%s%s #%d 选项组 #%d 的 data-multi 变化" % (prefix, label, i, j))
                elif oo["options"] != nn["options"]:
                    diffs.append("%s%s #%d 选项组 #%d 的选项文本或顺序变化（需同步 data-answer）" % (prefix, label, i, j))
    return diffs


class _ClassCollectParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.classes = set()

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k.lower() == "class" and v:
                self.classes.update(v.split())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def validate_node_fragment(html_text):
    """Hard safety/structure checks for a node fragment (shared core with build_tutorial)."""
    cur = (html_text or "").strip()
    if not cur:
        return ["节点内容为空"]
    problems = build_tutorial.fragment_hard_errors(cur, kind="node")
    if re.search(r'\b(?:src|href)\s*=\s*["\']?\s*(?:https?:)?//', cur, re.I):
        problems.append("包含外部链接资源（src/href 指向 http(s) 或 //）")
    past_blocks = build_tutorial.div_blocks(cur, "past-q")
    quiz_blocks = build_tutorial.div_blocks(cur, "quiz-item")
    if not (1 <= len(past_blocks) <= 2):
        problems.append("顶层真题 .past-q 块数必须为 1–2（当前 %d）" % len(past_blocks))
    if len(quiz_blocks) < 1:
        problems.append("缺少顶层自测题 .quiz-item")
    return problems


def terminate_process_tree(proc):
    """Terminate agent process and its children (Windows taskkill /T, POSIX process group)."""
    if proc is None:
        return
    try:
        if proc.poll() is not None:
            return
    except Exception:
        pass
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        except Exception:
            pass
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass
    try:
        proc.wait(timeout=10)
    except Exception:
        pass


def _diff_hunks(base_lines, other_lines):
    sm = difflib.SequenceMatcher(None, base_lines, other_lines, autojunk=False)
    hunks = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            hunks.append((i1, i2, other_lines[j1:j2]))
    return hunks


def _apply_region(base_lines, start, end, hunks):
    out = []
    pos = start
    for i1, i2, repl in sorted(hunks, key=lambda h: (h[0], h[1])):
        if i1 < pos:
            raise ValueError("overlapping hunks within one side")
        out.extend(base_lines[pos:i1])
        out.extend(repl)
        pos = i2
    out.extend(base_lines[pos:end])
    return out


def merge_concurrent_text(base, live, staged, label="节点"):
    """Three-way merge: live (concurrent external edits) + staged (agent edits) over base.

    Disjoint edits are both preserved; overlapping edits raise ValueError rather than
    silently clobbering either writer.
    """
    if live == base:
        return staged
    if staged == base or live == staged:
        return live
    b_lines = base.splitlines(True)
    live_hunks = _diff_hunks(b_lines, live.splitlines(True))
    staged_hunks = _diff_hunks(b_lines, staged.splitlines(True))
    all_hunks = [(i1, i2, r, 0) for i1, i2, r in live_hunks] + \
                [(i1, i2, r, 1) for i1, i2, r in staged_hunks]
    all_hunks.sort(key=lambda h: (h[0], h[1], h[3]))
    merged = []
    pos = 0
    idx = 0
    while idx < len(all_hunks):
        start = all_hunks[idx][0]
        end = all_hunks[idx][1]
        group = [all_hunks[idx]]
        idx += 1
        # Group touching/overlapping ranges conservatively (insertions at the same
        # position also land in one group and must agree or conflict).
        while idx < len(all_hunks) and all_hunks[idx][0] <= end:
            end = max(end, all_hunks[idx][1])
            group.append(all_hunks[idx])
            idx += 1
        merged.extend(b_lines[pos:start])
        lh = [(a, b, r) for a, b, r, side in group if side == 0]
        sh = [(a, b, r) for a, b, r, side in group if side == 1]
        if lh and sh:
            l_out = _apply_region(b_lines, start, end, lh)
            s_out = _apply_region(b_lines, start, end, sh)
            if l_out != s_out:
                raise ValueError("%s 在并发编辑区发生重叠冲突" % label)
            merged.extend(l_out)
        elif lh:
            merged.extend(_apply_region(b_lines, start, end, lh))
        else:
            merged.extend(_apply_region(b_lines, start, end, sh))
        pos = end
    merged.extend(b_lines[pos:])
    return "".join(merged)


def find_outline_node(outline, node_id):
    def walk(items):
        for it in items or []:
            if isinstance(it, dict):
                if str(it.get("id") or "") == node_id:
                    return it
                got = walk(it.get("children"))
                if got is not None:
                    return got
        return None
    for p in (outline.get("pages") or []):
        if isinstance(p, dict):
            got = walk(p.get("children"))
            if got is not None:
                return got
    return None


def next_batch_rev(revs, sent_rev=0):
    """Unified rev rule: max(current global max rev, sent_rev) + 1 for changed nodes."""
    rn = revs.get("nodes") if isinstance(revs, dict) and isinstance(revs.get("nodes"), dict) else {}
    max_rev = 0
    for v in rn.values():
        if isinstance(v, dict):
            try:
                max_rev = max(max_rev, int(v.get("rev") or 0))
            except Exception:
                pass
    try:
        sent = int(sent_rev or 0)
    except Exception:
        sent = 0
    return max(sent, max_rev) + 1


def short_prompt(work_rel):
    return (
        "请先用文件读取工具完整读取当前工作目录下的文件 %s，并严格按其中的要求改写教程片段。"
        "只用当前环境的文件读取/编辑/补丁工具修改其中列出的 nodes/ 下 HTML 片段文件，并把总结 JSON 写入指定的 summary.json。"
        "不要运行构建或测试脚本、Python 或联网；除补丁编辑外不要执行 Shell 命令，不要修改其他文件。" % work_rel
    )


AGENT_LABELS = dict({k: p.get("label", k) for k, p in ap_reg.BUILTIN_PROFILES.items()})
AGENT_LABELS.update({"cbc": "CodeBuddy（cbc 命令）", "custom": "自定义 agent 命令（--agent-cmd）"})


def agent_label_for(mode, profiles_file=None):
    try:
        return ap_reg.profile_label(mode, ap_reg.load_profiles(profiles_file))
    except ValueError:
        return AGENT_LABELS.get(mode, mode)


def _profile_key_for_mode(mode, profiles):
    if mode == "cbc" and "codebuddy" in profiles:
        return "codebuddy"
    if mode in profiles:
        return mode
    got = ap_reg.canonical_kind(mode, profiles)
    return got if got in profiles else ""


def quote_arg(s):
    s = str(s)
    return ('"' + s + '"') if re.search(r'\s', s) else s


def find_node_exe():
    exe = shutil.which("node")
    if exe:
        return exe
    cands = []
    ndb = os.environ.get("CODEBUDDY_NODE_BIN")
    if ndb:
        cands.extend([os.path.join(ndb, "node.exe"), os.path.join(ndb, "node"), os.path.join(ndb, "bin", "node")])
    home = str(Path.home())
    cands.extend(glob.glob(os.path.join(home, ".workbuddy", "binaries", "node", "versions", "*", "node.exe")))
    cands.extend(glob.glob(os.path.join(home, ".workbuddy", "binaries", "node", "versions", "*", "bin", "node")))
    cands.extend(glob.glob(os.path.join(home, ".workbuddy", "binaries", "node", "*", "node.exe")))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def find_bundled_codebuddy():
    """Locate the CodeBuddy CLI bundled with WorkBuddy (Windows / macOS / Linux)."""
    rel_cli = os.path.join("app.asar.unpacked", "cli", "bin", "codebuddy")
    cli_candidates = []
    for key in ("WORKBUDDY_APP_PATH", "WORKBUDDY_RESOURCES_PATH"):
        base = os.environ.get(key)
        if base:
            for b in (Path(base), Path(base).parent, Path(base).parent.parent):
                cli_candidates.append(str(b / rel_cli))
                cli_candidates.append(str(b / "cli" / "bin" / "codebuddy"))
    cli_candidates.append("/Applications/WorkBuddy.app/Contents/Resources/" + rel_cli.replace("\\", "/"))
    if sys.platform == "darwin":
        cli_candidates.append(str(Path.home() / "Applications/WorkBuddy.app/Contents/Resources" / rel_cli))

    for cli in cli_candidates:
        if cli and os.path.isfile(cli):
            node = find_node_exe()
            if node:
                return [node, cli]

    roots = []
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        roots.append(local_app)
    roots.append(str(Path.home() / "AppData" / "Local"))
    for drive in ("C:/", "D:/", "E:/"):
        roots.extend([drive + "/workbuddy", drive + "/Program Files/workbuddy", drive + "/Program Files (x86)/workbuddy"])
    found = []
    for r in roots:
        for pat in (
            os.path.join(r, "workbuddy", "versions", "*", "resources", rel_cli),
            os.path.join(r, "versions", "*", "resources", rel_cli),
            os.path.join(r, "WorkBuddy", "resources", rel_cli),
            os.path.join(r, "Programs", "WorkBuddy", "resources", rel_cli),
            os.path.join(r, "Programs", "workbuddy", "resources", rel_cli),
        ):
            found.extend(glob.glob(pat))
    found = [f for f in found if os.path.isfile(f)]
    if found:
        found.sort()
        node = find_node_exe()
        if node:
            return [node, found[-1]]
    return None


def detect_host_agent(profiles_file=None, environ=None):
    """Infer which host agent is running us from verified session environment markers."""
    try:
        profiles = ap_reg.load_profiles(profiles_file)
    except ValueError:
        profiles = ap_reg.BUILTIN_PROFILES
    return ap_reg.detect_host_kind(profiles, environ=environ)


def _split_custom_command(custom):
    try:
        if os.name == "nt":
            raw = shlex.split(custom, posix=False)
            return [tok[1:-1] if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ("'", '"') else tok for tok in raw]
        return shlex.split(custom, posix=True)
    except ValueError:
        return shlex.split(custom, posix=False)


def _format_profile_args(p, sp, full_prompt):
    """Expand placeholders in profile args; return (args_out, use_stdin)."""
    raw_args = [str(a) for a in (p.get("args") or [])]
    prompt_via_stdin = (p.get("prompt_via") == "stdin") or ("{stdin}" in " ".join(raw_args))
    out = []
    used_ph = False
    for tok in raw_args:
        if "{stdin}" in tok:
            tok = tok.replace("{stdin}", "").strip()
            if not tok:
                continue
        if "{prompt_file}" in tok:
            used_ph = True
            tok = tok.replace("{prompt_file}", WORK_DIRNAME + "/prompt.md")
        if "{full_prompt}" in tok:
            used_ph = True
            tok = tok.replace("{full_prompt}", full_prompt or sp)
        if "{prompt}" in tok:
            used_ph = True
            tok = tok.replace("{prompt}", sp)
        out.append(tok)
    if not prompt_via_stdin and not used_ph:
        out.append(sp)
    return out, prompt_via_stdin


def _argv_for_kind(kind, sp, full_prompt="", profiles=None, explicit=True):
    """Build concrete argv for a profile kind, or None if unavailable. Mode label is second element."""
    profiles = profiles or ap_reg.BUILTIN_PROFILES
    kind = ap_reg.canonical_kind(kind, profiles)
    p = profiles.get(kind)
    if not p:
        return None
    full_prompt = full_prompt or sp
    tail, _ = _format_profile_args(p, sp, full_prompt)
    if p.get("bundled"):
        bundled = find_bundled_codebuddy()
        if not bundled:
            return None
        return (list(bundled) + tail, "codebuddy-bundled")

    exe = None
    mode_out = kind
    bp = str(p.get("bin_path") or "").strip()
    if bp:
        exe = bp if os.path.isfile(bp) else (shutil.which(bp) or None)
    if not exe:
        for name in p.get("bins") or []:
            hit = shutil.which(name)
            if hit:
                exe = hit
                if kind == "codebuddy" and str(name).lower() == "cbc":
                    mode_out = "cbc"
                break
    if not exe and explicit:
        for name in p.get("explicit_extra_bins") or []:
            hit = shutil.which(name)
            if hit:
                exe = hit
                break
    if exe:
        return ([exe] + tail, mode_out)

    fb = p.get("fallback_profile")
    if fb and fb != kind:
        return _argv_for_kind(fb, sp, full_prompt=full_prompt, profiles=profiles, explicit=explicit)
    return None


def resolve_agent_cmd(agent_cmd=None, agent=None, profiles_file=None):
    """Return (argv, mode_label). Honors --agent-cmd/ECT_AGENT_CMD, then --agent/ECT_AGENT, host env, PATH."""
    try:
        profiles = ap_reg.load_profiles(profiles_file)
    except ValueError as e:
        return None, str(e)

    custom = (agent_cmd or os.environ.get("ECT_AGENT_CMD") or "").strip()
    sp = short_prompt(WORK_DIRNAME + "/prompt.md")
    full_prompt = (Path(WORK_DIRNAME) / "prompt.md").as_posix()
    if custom:
        raw_argv = _split_custom_command(custom)
        argv = []
        has_ph = False
        for tok in raw_argv:
            if tok.strip() == "{stdin}":
                has_ph = True
                continue
            if any(ph in tok for ph in ("{prompt_file}", "{prompt}", "{full_prompt}")):
                has_ph = True
            argv.append(tok.replace("{prompt_file}", WORK_DIRNAME + "/prompt.md").replace("{prompt}", sp))
        if not has_ph and not os.environ.get("ECT_AGENT_STDIN"):
            argv.append(sp)
        return argv, "custom"

    want_raw = (agent or os.environ.get("ECT_AGENT") or "").strip()
    if want_raw:
        want = ap_reg.canonical_kind(want_raw, profiles)
        if want not in profiles:
            avail = ", ".join(sorted(k for k in profiles if k != "codebuddy-bundled"))
            return None, "未知 agent 名称 %r（可选：%s；其他 CLI 请用 --agent-cmd 或 --agent-profiles）" % (want_raw, avail)
        got = _argv_for_kind(want, sp, profiles=profiles, explicit=True)
        if got:
            return got
        p = profiles.get(want) or {}
        bins = list(p.get("bins") or []) or ([p["bin_path"]] if p.get("bin_path") else ["bundled CLI"])
        return None, ("指定的 agent %r（%s）在本机未找到可执行命令。请先安装并确认在 PATH 上，或用 --agent-cmd 指定命令；"
                      "若它未登录请先运行登录命令。" % (want, "/".join(bins)))

    host = ap_reg.detect_host_kind(profiles)
    order = []
    for k in ([host] if host else []) + list(ap_reg.DEFAULT_AUTO_ORDER):
        if k and k not in order and k in profiles:
            order.append(k)
    for k in order:
        got = _argv_for_kind(k, sp, profiles=profiles, explicit=False)
        if got:
            return got
    avail = ", ".join(ap_reg.DEFAULT_AUTO_ORDER)
    return None, ("未找到本机 agent 命令行（%s 均不在 PATH，也没找到 WorkBuddy 内置 CLI）。"
                  "请重启桥接时加 --agent <%s>、--agent-cmd \"<命令>\"（支持 {prompt_file}/{prompt}/{stdin}）或 --agent-profiles 配置"
                  % (avail, "|".join(ap_reg.DEFAULT_AUTO_ORDER)))


def agent_stdin_needed(mode, agent_cmd=None, profiles_file=None):
    if os.environ.get("ECT_AGENT_STDIN") and mode == "custom":
        return True
    if mode == "custom":
        custom = (agent_cmd or os.environ.get("ECT_AGENT_CMD") or "")
        return "{stdin}" in custom or "{full_prompt}" in custom
    try:
        profiles = ap_reg.load_profiles(profiles_file)
    except ValueError:
        profiles = ap_reg.BUILTIN_PROFILES
    pkey = _profile_key_for_mode(mode, profiles)
    p = profiles.get(pkey) or {}
    return p.get("prompt_via") == "stdin" or "{stdin}" in " ".join(p.get("args") or [])


def _expand_runtime_prompt_tokens(argv, full_prompt, mode):
    """Replace runtime full-prompt placeholders right before spawning the child process."""
    out = []
    for tok in argv:
        out.append(str(tok).replace("{full_prompt}", full_prompt))
    return out


def clean_child_env():
    """Strip parent-session IPC/hook/sandbox vars so a spawned CLI runs as an independent session.

    Without this, a bridge launched inside WorkBuddy/Claude Code passes its own session id, MCP proxy,
    approval hooks and sandbox pipes down to the child CLI, which then fails auth or sandbox checks.
    """
    drop_exact = {
        "CODEBUDDY_MCP_CONFIG", "CODEBUDDY_SESSION_ID", "CODEBUDDY_CONVERSATION_MESSAGE_ID",
        "CODEBUDDY_CONVERSATION_REQUEST_ID", "CODEBUDDY_ROOT_REQUEST_ID", "CODEBUDDY_TOOL_CALL_ID",
        "CODEBUDDY_DOCUMENT_IPC_ADDRESS", "CODEBUDDY_DOCUMENT_TOKEN", "CODEBUDDY_SERVICE_PROXY_URL",
        "CODEBUDDY_VLM_AUTH_TOKEN", "CODEBUDDY_VLM_CHAT_URL", "CODEBUDDY_VLM_CONTEXT", "CODEBUDDY_VLM_MODEL",
        "CODEBUDDY_REMOTE_AGENTS_URL", "CODEBUDDY_REMOTE_AGENTS_TOKEN", "CODEBUDDY_COMMAND_APPROVAL_PATTERNS",
        "CODEBUDDY_APPROVAL_MEMORY_GROUPS", "CODEBUDDY_ALWAYS_APPROVAL_OVERRIDES_HOOK_ASK",
        "CODEBUDDY_ENV_FILE", "CODEBUDDY_CUSTOM_HEADERS",
        "CLAUDE_SESSION_ID", "CLAUDE_PROJECT_DIR", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT",
        "CODEX_SANDBOX", "CODEX_THREAD_ID",
        # Session-only markers of other agent CLIs (API keys / config homes like KIMI_CODE_HOME are kept):
        "GEMINI_SESSION_ID", "GEMINI_CLI", "KIMI_SESSION_ID", "KIMI_CODE_SESSION_ID",
        "CURSOR_TRACE_ID", "OPENCODE_SESSION_ID", "OPENCODE_RUN_ID",
    }
    drop_prefix = (
        "SANDBOX_", "CODEBUDDY_SAFE_DELETE_", "CODEBUDDY_HOOK", "CODEBUDDY_DOCUMENT_",
        "CODEBUDDY_PAC_", "WORKBUDDY_PAC_", "WORKBUDDY_DAEMON_", "WORKBUDDY_DESKTOP_",
        "WORKBUDDY_DOCUMENT_", "WECOM_CLI_",
    )
    env = {}
    for k, v in os.environ.items():
        if k in drop_exact or k.startswith(drop_prefix) or k.endswith("_IPC_ADDRESS"):
            continue
        env[k] = v
    return env


AUTH_RE = re.compile(r"login_required|not logged in|please log ?in|please sign in|unauthorized|"
                     r"authentication (?:required|failed)|invalid.{0,12}api.?key|\b401\b|"
                     r"未登录|请先登录|登录失败|登录过期|凭证过期|登录状态失效", re.I)
PERM_RE = re.compile(r"permission denied|eperm|eacces|access is denied|operation not permitted|"
                     r"blocked by|program blacklist|blacklist|sandbox (?:execution|policy|rejected)|"
                     r"approval required|requires approval|permission prompt|not approved|denied by user|"
                     r"tool use.*(?:denied|not allowed)|拒绝访问|权限不足|没有权限|未授权|审批未通过|安全策略拦截", re.I)


def login_command_for(argv, mode, auth_out=None, profiles_file=None):
    """Command the reader can run in their own terminal to log in to the local agent CLI."""
    if not argv:
        return ""
    helper = HERE / "web_login_codebuddy.py"
    if mode == "codebuddy-bundled" and helper.is_file():
        # Only the WorkBuddy-bundled lite-wb CLI lacks an interactive TUI and needs the OAuth helper.
        parts = [sys.executable, str(helper)]
        if auth_out:
            parts += ["--out", str(auth_out)]
        return subprocess.list2cmdline(parts)
    if mode in ("codebuddy", "codebuddy-bundled", "cbc"):
        if len(argv) >= 2 and "node" in os.path.basename(str(argv[0])).lower():
            parts = [str(argv[0]), str(argv[1])]
        else:
            parts = [str(argv[0])]
        return subprocess.list2cmdline(parts) if os.name == "nt" else shlex.join(parts)
    if mode == "custom":
        custom_login = (os.environ.get("ECT_AGENT_LOGIN_CMD") or "").strip()
        return custom_login
    try:
        profiles = ap_reg.load_profiles(profiles_file)
    except ValueError:
        profiles = ap_reg.BUILTIN_PROFILES
    pkey = _profile_key_for_mode(mode, profiles) or mode
    p = profiles.get(pkey) or {}
    if p.get("login_cmd"):
        return str(p["login_cmd"]).replace("{bin}", str(argv[0]))
    if len(argv) >= 2 and "node" in os.path.basename(str(argv[0])).lower():
        parts = [str(argv[0]), str(argv[1])]
    else:
        parts = [str(argv[0])]
    parts += [str(x) for x in (p.get("login_tail") or [])]
    return subprocess.list2cmdline(parts) if os.name == "nt" else shlex.join(parts)


def classify_agent_error(message, log_tail="", mode="", log_file=""):
    """Return (errorCode, hint) for the frontend permission dialog."""
    blob = (message or "") + "\n" + (log_tail or "")
    if "content_drift" in blob:
        return ("content_drift",
                "本次改写触碰了原有真题/自测的题干、来源、选项或正确答案，本次提交未生效以保护教材可信度。"
                "可重试；若确实要按疑问替换某道题，请让 agent 在 summary.json 的 replacedItems 中声明对应位置并说明原因。")
    if "content_conflict" in blob:
        return ("content_conflict",
                "改写期间同一节点内容被其他操作同时修改，为避免覆盖对方修改已中止提交；对方写入的内容已保留，请直接重试更新。")
    if "content_quality" in blob:
        return ("content_quality",
                "本次改写引入了新的题目结构/答案块/选项配置问题，已自动回滚以保护原教材。可点「重试」再试一次。")
    if "agent_missing" in blob.lower() or "找不到命令" in blob or "未找到本机 agent" in blob:
        return "agent_missing", "本机未找到可调用的 agent 命令行，请指定 --agent 或 --agent-cmd 后重启桥接。"
    if "超时" in blob or "timed out" in blob.lower() or "timeout" in blob.lower():
        return "timeout", "本机 agent 执行超时。可增大 --agent-timeout 后重启桥接，或在弹窗点「重试」。"
    if AUTH_RE.search(blob):
        hint = "本机 agent 命令行还没有独立登录态（WorkBuddy 桌面端的登录不会自动移交给单独启动的命令行进程）。"
        if mode == "claude":
            hint += "请运行下方命令进入 Claude Code，再输入 /login 完成登录；也可在环境中配置 ANTHROPIC_API_KEY。"
        elif mode == "codex":
            hint += "请运行下方命令（codex login）在浏览器完成登录；也可配置 OPENAI_API_KEY。"
        elif mode == "codebuddy-bundled":
            hint += "请在你电脑的系统终端里运行下方登录命令：它会自动打开浏览器让你确认授权并把登录态写入本 CLI 的凭据文件（内置精简版无交互界面，不要直接运行 node bin/codebuddy）。登录一次后回到本页点「我已完成登录，重试更新」即可。"
        else:
            hint += "请在你自己的系统终端里运行下方登录命令进入交互界面、按提示完成登录（如提示输入 /login 就输入它），或在本机环境中设置 CODEBUDDY_AUTH_TOKEN / CODEBUDDY_API_KEY。登录一次后，回到本页点「重试」即可。"
        return "auth_required", hint
    if PERM_RE.search(blob):
        return ("permission_denied",
                "本机 agent 或沙箱拦截了文件/凭据访问权限。若出现系统或终端授权提示请点「允许」；"
                "若桥接运行在带沙箱限制的 agent 会话中，请在你电脑的系统终端（命令提示符 / 终端）里重新运行启动命令，再点「重试」。")
    return ("rewrite_failed",
            "本机 agent 未完成有效改写（未改动文件或结果不符合三块结构，源文件已回滚）。可查看日志后重试，或调整 --agent-cmd。")


class BridgeOpError(RuntimeError):
    def __init__(self, msg, code):
        super().__init__(msg)
        self.code = code


class Bridge(object):
    def __init__(self, src, out, port, token, agent_cmd=None, agent_timeout=600, agent=None, profiles_file=None):
        self.src = src
        self.out = out
        self.port = port
        self.token = token
        self.url = "http://127.0.0.1:%d" % port
        self.lock = threading.RLock()
        self.jobs = {}
        self.jobs_lock = threading.Lock()
        self.agent_cmd = agent_cmd
        self.agent = agent
        self.profiles_file = profiles_file
        self.agent_timeout = agent_timeout
        self.auth_file = self.src / WORK_DIRNAME / "auth-session.json"
        self.course = ""
        self.node_files = {}
        self._load_outline()
        script_path = Path(__file__).resolve()
        cmd_parts = [sys.executable, str(script_path),
                     "--src", str(self.src), "--out", str(self.out), "--port", str(port)]
        if agent_cmd:
            cmd_parts += ["--agent-cmd", agent_cmd]
        else:
            # Pin the resolved agent into startCmd so restarting from a plain terminal
            # (without IDE host env vars) still bridges to the same local agent.
            _, m0 = resolve_agent_cmd(self.agent_cmd, self.agent, self.profiles_file)
            if m0 in ("codebuddy", "codebuddy-bundled", "cbc"):
                pinned = "codebuddy"
            elif m0 == "custom":
                pinned = ""
                env_cmd = os.environ.get("ECT_AGENT_CMD") or ""
                if env_cmd:
                    cmd_parts += ["--agent-cmd", env_cmd]
            elif m0:
                pinned = m0
            else:
                pinned = agent or ""
            if pinned:
                cmd_parts += ["--agent", pinned]
        if self.profiles_file:
            cmd_parts += ["--agent-profiles", str(self.profiles_file)]
        if agent_timeout and int(agent_timeout) != 600:
            cmd_parts += ["--agent-timeout", str(int(agent_timeout))]
        self.start_cmd = subprocess.list2cmdline(cmd_parts) if os.name == "nt" else shlex.join(cmd_parts)

    def _load_outline(self):
        pp = self.src / "outline.json"
        if not pp.exists():
            die("outline.json not found in %s" % self.src)
        try:
            self.outline = json.loads(pp.read_text(encoding="utf-8"))
        except Exception as e:
            die("outline.json is not valid JSON: %s" % e)
        self.course = str(self.outline.get("course") or "课程")
        self.node_files = collect_nodes(self.outline)

    def _bridge_label(self):
        argv0, m0 = resolve_agent_cmd(self.agent_cmd, self.agent, self.profiles_file)
        return agent_label_for(m0, self.profiles_file) if argv0 else ""

    def collect_warnings(self):
        """Collect build_tutorial warnings without writing the output HTML; None if build fails."""
        try:
            res = build_tutorial.build(
                src=self.src, out=self.out, bridge_url=self.url, bridge_token=self.token,
                bridge_start_cmd=self.start_cmd, bridge_agent_label=self._bridge_label(),
                write=False)
            return list(res.get("warnings") or [])
        except Exception:
            return None

    def _new_warnings(self, baseline_counter):
        if baseline_counter is None:
            return []
        after = self.collect_warnings()
        if after is None:
            return ["本次修改导致构建器结构/安全校验失败（BuildError），已拒绝提交"]
        return list((Counter(after) - baseline_counter).elements())

    def build(self):
        argv0, m0 = resolve_agent_cmd(self.agent_cmd, self.agent, self.profiles_file)
        lbl = agent_label_for(m0, self.profiles_file) if argv0 else ""
        try:
            state = {"url": self.url, "token": self.token, "startCmd": self.start_cmd,
                     "agentLabel": lbl, "loginCmd": login_command_for(argv0, m0, self.auth_file, self.profiles_file)}
            (self.src / ".ect-bridge.json").write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        cmd = [
            sys.executable, str(BUILD),
            "--src", str(self.src), "--out", str(self.out),
            "--bridge-url", self.url, "--bridge-token", self.token,
            "--bridge-start-cmd", self.start_cmd,
        ]
        if lbl:
            cmd += ["--bridge-agent-label", lbl]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            tail = "\n".join((r.stdout or "").strip().splitlines()[-6:])
            raise RuntimeError("build failed: " + (tail or ("exit %d" % r.returncode)))
        return r.stdout or ""

    # ---------- agent-driven rewrite (/rewrite) ----------

    def child_env(self, mode):
        env = clean_child_env()
        # Only the bundled lite-wb CLI uses the bridge-managed workspace credential file created by
        # web_login_codebuddy.py. Standalone codebuddy uses its own default credential store so a
        # normal `codebuddy` terminal login is visible to child processes.
        if not self.agent_cmd and mode == "codebuddy-bundled":
            env["CODEBUDDY_AUTH_FILE_PATH"] = str(self.auth_file)
        return env

    def _scope_nodes(self, kp, depth):
        order, _ = subtree.walk_tree(self.outline)
        kids = {}
        index = {}
        for i in order:
            index[i.id] = i
            if i.parent_id:
                kids.setdefault(i.parent_id, []).append(i)
        target = index.get(kp)
        if not target:
            return []
        out = []
        seen = set()

        def rec(info, gen):
            if info.id in seen or gen > depth:
                return
            seen.add(info.id)
            out.append((info, gen))
            for c in kids.get(info.id, []):
                rec(c, gen + 1)

        rec(target, 0)
        return out

    def start_rewrite(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("body must be a JSON object")
        qs = payload.get("questions")
        if not isinstance(qs, list) or not qs:
            raise ValueError("questions must be a non-empty list")
        groups_order = []
        groups = {}
        clean_qs = []
        for q in qs:
            if not isinstance(q, dict):
                continue
            kp = str(q.get("kp") or "")
            if kp not in self.node_files:
                raise ValueError("unknown kp: %r" % kp)
            if kp not in groups:
                groups[kp] = []
                groups_order.append(kp)
            item = {
                "id": str(q.get("id") or ""),
                "type": str(q.get("type") or "")[:30],
                "text": str(q.get("text") or "").strip(),
            }
            groups[kp].append(item)
            clean_qs.append(dict(item, kp=kp))
        if not groups_order:
            raise ValueError("questions is empty after filtering")

        # Resolve agent BEFORE inserting the running placeholder; otherwise agent_missing would
        # leave a permanent running job behind and block all future updates with 409.
        argv, mode = resolve_agent_cmd(self.agent_cmd, self.agent, self.profiles_file)
        if argv is None:
            raise BridgeOpError(str(mode), "agent_missing")

        job_id = secrets.token_urlsafe(8)
        with self.jobs_lock:
            for j in self.jobs.values():
                if j.get("state") == "running":
                    raise RuntimeError("busy: 已有更新任务正在进行，请等它完成")
            self.jobs[job_id] = {"state": "running", "startedAt": time.time()}
            keys = sorted(self.jobs.keys(), key=lambda k: self.jobs[k].get("startedAt", 0))
            for old in keys[:-20]:
                self.jobs.pop(old, None)

        th = threading.Thread(target=self._run_rewrite, args=(job_id, groups_order, groups, clean_qs, argv, mode), daemon=True)
        th.start()
        return {"job": job_id, "questionCount": len(clean_qs)}

    def _run_rewrite(self, job_id, groups_order, groups, clean_qs, argv, mode):
        work_dir = self.src / WORK_DIRNAME
        stage_root = None
        try:
            if argv is None:
                raise RuntimeError(str(mode))
            self._load_outline()  # pick up edits made since bridge started
            depth_default = self.outline.get("rewriteDepth")
            depth_default = depth_default if isinstance(depth_default, int) and depth_default >= 0 else 2

            allowed = []
            submitted_qids = []
            for q in clean_qs:
                qid = q.get("id") or ""
                if qid and qid not in submitted_qids:
                    submitted_qids.append(qid)
            planned_upgrades = {}
            for kp in groups_order:
                nd = find_outline_node(self.outline, kp)
                if nd is not None and (nd.get("mode") or "standard") == "skim":
                    planned_upgrades[kp] = "standard"
            lines = [
                "# 期末速成教材 · 按疑问重写任务",
                "",
                "课程：**%s**" % self.course,
                "",
                AGENT_PROMPT_RULES,
                "## 运行目录与提交边界（重要）",
                "- 你当前的工作目录是桥接为本次任务创建的**临时隔离副本**，不是实时教程目录。",
                "- 只用相对路径修改本任务允许范围内的 `nodes/*.html`；不要改 `outline.json` 或 `pages/`，也不要读写副本外的路径。",
                "- 桥接验收通过后，只会把允许范围内、实际改过的节点合并回实时教程；副本里对其他文件的改动不会提交，实时目录里的并发外部修改也不会被回滚。",
                "",
                "## 本次疑问与改写范围",
                "",
            ]
            for gi, kp in enumerate(groups_order, 1):
                scope = self._scope_nodes(kp, depth_default)
                ids_in_scope = []
                for info, gen in scope:
                    if info.id not in allowed:
                        allowed.append(info.id)
                    ids_in_scope.append(info.id)
                node_title = kp
                for info, gen in scope:
                    if gen == 0:
                        node_title = info.title
                lines.append("### 疑问组 %d：知识点 %s「%s」" % (gi, kp, node_title))
                lines.append("读者提问：")
                for q in groups[kp]:
                    if not q["text"]:
                        continue
                    id_tag = ("（疑问 id：`%s`）" % q["id"]) if q["id"] else ""
                    prefix = ("[%s] " % q["type"]) if q["type"] else ""
                    lines.append("- " + id_tag + prefix + q["text"])
                lines.append("本组需改写范围（共 %d 个，该节点及向下 %d 代；只允许改这些文件）：%s" % (len(scope), depth_default, ", ".join(ids_in_scope)))
                lines.append("")
                for info, gen in scope:
                    rel = self.node_files.get(info.id) or info.node.get("file")
                    fp = self.src / rel
                    cur = fp.read_text(encoding="utf-8").strip() if fp.exists() else "（文件为空）"
                    lines.append("#### 文件 `%s`（节点 id=%s，标题：%s，第 %d 代，深度 mode=%s）" % (rel, info.id, info.title, gen, info.node.get("mode") or "standard"))
                    lines.append("```html")
                    lines.append(cur)
                    lines.append("```")
                    lines.append("")

            if planned_upgrades:
                lines.append("## 桥接 mode 升级（由桥接写 outline.json，你不要改 outline.json）")
                for up_nid, up_target in planned_upgrades.items():
                    lines.append("- 被问节点 `%s` 当前为 `skim`；验收通过且该节点有实际改写后，桥接会把它的 `mode` 升级为 `%s`。" % (up_nid, up_target))
                lines.append("因此这些被列出的节点正文按 `standard` 预算（200–300 字）补到位，自测题量必须达到 2–3 道：若原来不足 2 道，只在末尾追加新的 `<div class=\"quiz-item\">`（题号连续）；原有自测保持原顺序与内容，确需改题仍走 `replacedItems`。")
                lines.append("")

            summary_rel = WORK_DIRNAME + "/summary.json"
            lines.append("## 完成后写总结文件")
            lines.append("全部列出的文件改完后，用文件写入工具（如 Write 或你的原生写文件方式）把下面的 JSON 写到当前工作目录下的 `%s`（只写这一个总结文件）：" % summary_rel)
            lines.append('{"dimension":"从 %s 中选一个","note":"一句话说明改了什么（不超过30字）","changed":["实际改过的节点 id"],"replacedItems":[],"resolvedIds":["q-实际解决的疑问id"]}' % DIMENSIONS)
            lines.append('若按疑问显式替换了某道真题或自测题，在 `replacedItems` 中填入对应位置，格式为「节点id:past#序号」或「节点id:quiz#序号」（如 `["kp-1-1:past#1"]`）；只改正文讲解时保持 `[]`。未声明的题目/答案变化会被内容留存校验拦下。')
            lines.append('`resolvedIds` 必填且只能包含上方列出的疑问 id：只勾选在本次改写后已经在正文中**得到明确回答、真正解决**的疑问；没答到或只答了一部分的疑问不要写进去（桥接会让它们继续保持「待重讲」）。若一条也没解决就写 `[]`，漏写或非法值按 `[]` 处理。')
            lines.append("")

            prompt_text = "\n".join(lines)
            work_dir.mkdir(parents=True, exist_ok=True)
            (work_dir / "prompt.md").write_text(prompt_text, encoding="utf-8")

            # Run the agent in an isolated copy so it cannot clobber live files while
            # a parallel conversation edit is writing to src/.
            stage_root = Path(tempfile.mkdtemp(prefix="ect-stage-"))
            stage_src = stage_root / "src"
            stage_src.mkdir(parents=True, exist_ok=True)
            stage_work = stage_src / WORK_DIRNAME
            stage_work.mkdir(parents=True, exist_ok=True)
            (stage_work / "prompt.md").write_text(prompt_text, encoding="utf-8")
            for dn in ("nodes", "pages", "analysis"):
                sdir = self.src / dn
                if sdir.is_dir():
                    shutil.copytree(str(sdir), str(stage_src / dn),
                                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            for fn in ("outline.json", "revisions.json"):
                sfp = self.src / fn
                if sfp.is_file():
                    shutil.copy2(str(sfp), str(stage_src / fn))

            sum_path = stage_work / "summary.json"
            backups = {}          # stage path rel -> baseline text
            for nid, rel in self.node_files.items():
                fp = stage_src / rel
                backups[rel] = fp.read_text(encoding="utf-8") if fp.exists() else None
            extra_rels = ["outline.json"]
            for pg in self.outline.get("pages") or []:
                if isinstance(pg, dict) and pg.get("file"):
                    extra_rels.append(str(pg["file"]))
            extra_stage_backups = {}
            for rel in extra_rels:
                fp = stage_src / rel
                extra_stage_backups[rel] = fp.read_text(encoding="utf-8") if fp.exists() else None

            log_path = work_dir / "agent.log"
            rc = None
            use_stdin = agent_stdin_needed(mode, self.agent_cmd, self.profiles_file)
            run_argv = _expand_runtime_prompt_tokens(argv, prompt_text, mode)
            with open(str(log_path), "w", encoding="utf-8") as lf:
                try:
                    popen_kw = {}
                    if os.name != "nt":
                        popen_kw["start_new_session"] = True
                    proc = subprocess.Popen(
                        run_argv, cwd=str(stage_src), env=self.child_env(mode),
                        stdout=lf, stderr=subprocess.STDOUT,
                        stdin=(subprocess.PIPE if use_stdin else subprocess.DEVNULL),
                        creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
                        **popen_kw
                    )
                    try:
                        if use_stdin:
                            proc.communicate(input=prompt_text.encode("utf-8"), timeout=self.agent_timeout)
                            rc = proc.returncode
                        else:
                            rc = proc.wait(timeout=self.agent_timeout)
                    except subprocess.TimeoutExpired:
                        terminate_process_tree(proc)
                        raise RuntimeError("本机 agent 超时（超过 %d 秒已终止），临时副本已丢弃，实时源文件未受影响" % self.agent_timeout)
                except FileNotFoundError:
                    raise RuntimeError("agent_missing: 启动 agent 失败：找不到命令 %r（mode=%s）" % (argv[0], mode))
                except PermissionError as pe:
                    raise RuntimeError("permission_denied: 启动 agent 进程权限被拒：%s" % pe)

            log_tail = ""
            try:
                log_tail = log_path.read_text(encoding="utf-8", errors="replace").strip()[-1500:]
            except Exception:
                pass

            with self.lock:
                # Live state is read fresh at commit time; only staged edits to allowed
                # nodes are merged back. Non-node stage edits are reported but never copied.
                non_node_overwritten = []
                for rel, old in extra_stage_backups.items():
                    fp = stage_src / rel
                    cur = fp.read_text(encoding="utf-8") if fp.exists() else None
                    if cur != old:
                        non_node_overwritten.append(rel)

                changed_ids = []
                stage_texts, stage_bases = {}, {}
                for nid in allowed:
                    rel = self.node_files[nid]
                    fp = stage_src / rel
                    cur = fp.read_text(encoding="utf-8").strip() if fp.exists() else ""
                    base = (backups[rel] or "").strip()
                    if cur != base:
                        changed_ids.append(nid)
                        stage_texts[nid], stage_bases[nid] = cur, base

                dim, note, replaced_items = "", "", []
                s = {}
                if sum_path.exists():
                    try:
                        s = json.loads(sum_path.read_text(encoding="utf-8"))
                        if isinstance(s, dict):
                            dim = str(s.get("dimension") or "").strip()[:20]
                            note = str(s.get("note") or "").strip()[:60]
                            ri = s.get("replacedItems")
                            if isinstance(ri, list):
                                replaced_items = ri
                        else:
                            s = {}
                    except Exception:
                        s = {}
                try:
                    (work_dir / "summary.json").write_text(
                        json.dumps(s or {}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                except Exception:
                    pass

                raw_resolved = s.get("resolvedIds") if isinstance(s, dict) else None
                declared_res = set(str(x) for x in raw_resolved) if isinstance(raw_resolved, list) else set()
                resolved_now = [qid for qid in submitted_qids if qid in declared_res]

                rev_path = self.src / "revisions.json"
                outline_path = self.src / "outline.json"
                written = []

                def write_live(fp, text):
                    old = fp.read_text(encoding="utf-8") if fp.exists() else None
                    fp.write_text(text, encoding="utf-8")
                    written.append((fp, old, text))

                def undo_live():
                    # Only undo bytes that are still exactly what this bridge wrote; if an
                    # external writer changed the file afterwards, leave their version alone.
                    for fp, old, wrote in reversed(written):
                        try:
                            cur = fp.read_text(encoding="utf-8") if fp.exists() else None
                            if cur != wrote:
                                continue
                            if old is None:
                                if fp.exists():
                                    fp.unlink()
                            else:
                                fp.write_text(old, encoding="utf-8")
                        except Exception:
                            pass

                try:
                    if not changed_ids:
                        raise RuntimeError("本机 agent 没有改写任何节点文件（exit %s）。%s" % (rc, log_tail[-600:]))

                    # Content retention applies to the agent's staged diff, not to concurrent
                    # external edits that happened to be merged in from the live tree.
                    drift = []
                    for nid in changed_ids:
                        probs = validate_node_fragment(stage_texts[nid])
                        if probs:
                            raise RuntimeError("content_quality: 节点 %s 改写未通过结构/安全校验：%s（本次提交未生效）"
                                               % (nid, "；".join(probs[:4])))
                        drift.extend(check_content_retention(
                            stage_bases[nid], stage_texts[nid],
                            declared=replaced_items, node_id=nid,
                            allow_quiz_growth=(nid in planned_upgrades)))
                    if drift:
                        raise RuntimeError("content_drift: 原有题目/答案发生未声明改动，本次提交未生效：%s" % "；".join(drift[:8]))

                    merged_nodes = {}
                    for nid in changed_ids:
                        live_fp = self.src / self.node_files[nid]
                        live_txt = live_fp.read_text(encoding="utf-8").strip() if live_fp.exists() else ""
                        try:
                            merged = merge_concurrent_text(
                                stage_bases[nid], live_txt, stage_texts[nid], label=nid)
                        except ValueError as me:
                            raise RuntimeError("content_conflict: %s；为避免覆盖并发修改已中止提交，请重试" % me)
                        probs = validate_node_fragment(merged)
                        if probs:
                            raise RuntimeError("content_quality: 合并后的节点 %s 未通过结构校验：%s" % (nid, "；".join(probs[:4])))
                        merged_nodes[nid] = merged + "\n"

                    live_outline_text = outline_path.read_text(encoding="utf-8")
                    live_outline = json.loads(live_outline_text)
                    actual_upgrades = {}
                    for up_nid, target in planned_upgrades.items():
                        if up_nid in changed_ids:
                            nd = find_outline_node(live_outline, up_nid)
                            if nd is not None and (nd.get("mode") or "standard") == "skim":
                                nd["mode"] = target
                                actual_upgrades[up_nid] = target
                    new_outline_text = (json.dumps(live_outline, ensure_ascii=False, indent=2) + "\n") if actual_upgrades else live_outline_text

                    if not dim:
                        types = [q["type"] for q in clean_qs if q.get("type")]
                        dim = types[0] if types else "综合理解"
                    if not note:
                        note = "按你的疑问重讲了这一节"
                    if actual_upgrades and "mode" not in note:
                        note = (note[:44] + "；mode→standard")[:60]
                    if non_node_overwritten and "非目标文件" not in note:
                        note = (note[:36] + "（副本中非目标文件改动未提交）")[:60]

                    revs = {}
                    old_rev_now = rev_path.read_text(encoding="utf-8") if rev_path.exists() else ""
                    if old_rev_now:
                        try:
                            revs = json.loads(old_rev_now) or {}
                            if not isinstance(revs, dict):
                                revs = {}
                        except Exception:
                            revs = {}
                    rn = dict(revs.get("nodes")) if isinstance(revs.get("nodes"), dict) else {}
                    rl = list(revs.get("resolved")) if isinstance(revs.get("resolved"), list) else []
                    rev = next_batch_rev({"nodes": rn}, 0)
                    now_ms = int(time.time() * 1000)
                    for nid in changed_ids:
                        rn[nid] = {"rev": rev, "dimension": dim, "note": note, "at": now_ms}
                    for qid in resolved_now:
                        if qid not in rl:
                            rl.append(qid)
                    revs["nodes"] = rn
                    revs["resolved"] = rl
                    if not isinstance(revs.get("scopes"), list):
                        revs["scopes"] = []

                    baseline_warns = self.collect_warnings()
                    baseline_counter = Counter(baseline_warns) if baseline_warns is not None else None

                    for nid, text in merged_nodes.items():
                        write_live(self.src / self.node_files[nid], text)
                    if actual_upgrades:
                        write_live(outline_path, new_outline_text)
                    write_live(rev_path, json.dumps(revs, ensure_ascii=False, indent=2) + "\n")

                    new_warns = self._new_warnings(baseline_counter)
                    if new_warns:
                        raise RuntimeError("content_quality: 本次重写引入了 %d 条新的构建警告，本次提交已撤销：%s"
                                           % (len(new_warns), "；".join(new_warns[:4])))
                    self.build()
                    self._load_outline()
                except Exception:
                    undo_live()
                    self._load_outline()
                    try:
                        self.build()
                    except Exception:
                        pass
                    raise

            with self.jobs_lock:
                self.jobs[job_id] = {
                    "state": "done", "changed": changed_ids, "rev": rev,
                    "dimension": dim, "note": note,
                    "resolvedCount": len(resolved_now), "resolvedIds": resolved_now,
                    "questionCount": len(clean_qs), "modeUpgrades": actual_upgrades,
                    "finishedAt": time.time(),
                }
        except Exception as e:
            msg = str(e)
            raw_code = msg.split(":", 1)[0].strip()
            log_tail = ""
            try:
                log_tail = (work_dir / "agent.log").read_text(encoding="utf-8", errors="replace").strip()[-2000:]
            except Exception:
                pass
            if raw_code in ("agent_missing", "permission_denied"):
                code = raw_code
                msg = msg.split(":", 1)[1].strip()
                _, hint = classify_agent_error(" " + code.replace("_", " "), "", mode)
            else:
                code, hint = classify_agent_error(msg, log_tail, mode)
            with self.jobs_lock:
                self.jobs[job_id] = {
                    "state": "error", "error": msg[:800], "errorCode": code, "hint": hint,
                    "logFile": str(work_dir / "agent.log"), "agentMode": mode, "loginCmd": login_command_for(argv, mode, self.auth_file, self.profiles_file),
                    "finishedAt": time.time(),
                }
        finally:
            if stage_root is not None:
                shutil.rmtree(str(stage_root), ignore_errors=True)

    # ---------- manual apply (/apply, kept for agent scripts) ----------

    def apply(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("body must be a JSON object")
        kp = str(payload.get("kp") or "")
        if kp not in self.node_files:
            raise ValueError("unknown kp: %r" % kp)
        raw_nodes = payload.get("nodes")
        if not isinstance(raw_nodes, dict) or not raw_nodes:
            raise ValueError("nodes must be a non-empty object")
        nodes = {}
        for nid, html in raw_nodes.items():
            nid = str(nid)
            if nid not in self.node_files:
                raise ValueError("unknown node id: %r" % nid)
            raw_html = str(html or "").strip()
            frag_probs = validate_node_fragment(raw_html)
            if frag_probs:
                raise ValueError("节点 %s 未通过结构/安全校验：%s" % (nid, "；".join(frag_probs[:4])))
            nodes[nid] = raw_html
        if kp not in nodes:
            raise ValueError("nodes must include the questioned node %r" % kp)
        try:
            sent_rev = int(payload.get("rev") or 0)
        except Exception:
            sent_rev = 0
        dim = str(payload.get("dimension") or "").strip()[:20]
        note = str(payload.get("note") or "").strip()[:60]
        resolved_add = [str(x) for x in (payload.get("resolved") or []) if str(x).strip()]

        rev_path = self.src / "revisions.json"

        with self.lock:
            with self.jobs_lock:
                for j in self.jobs.values():
                    if j.get("state") == "running":
                        raise RuntimeError("busy: 已有更新任务正在进行，请等它完成")

            # Content retention check against disk BEFORE writing anything.
            declared = payload.get("replacedItems")
            drift = []
            backups = {}
            for nid, html in nodes.items():
                fp = self.src / self.node_files[nid]
                old = fp.read_text(encoding="utf-8") if fp.exists() else ""
                backups[fp] = old if fp.exists() else None
                drift.extend(check_content_retention(old, html, declared=declared, node_id=nid))
            if drift:
                raise ValueError("content_drift: 原有题目/答案发生未声明改动：%s" % "；".join(drift[:6]))

            old_rev_text = rev_path.read_text(encoding="utf-8") if rev_path.exists() else None
            try:
                revs = json.loads(old_rev_text) if old_rev_text else {}
                if not isinstance(revs, dict):
                    revs = {}
            except Exception:
                revs = {}
            rn = dict(revs.get("nodes")) if isinstance(revs.get("nodes"), dict) else {}
            rl = list(revs.get("resolved")) if isinstance(revs.get("resolved"), list) else []
            rev = next_batch_rev({"nodes": rn}, sent_rev)
            for nid in nodes:
                rn[nid] = {"rev": rev, "dimension": dim, "note": note}
            for qid in resolved_add:
                if qid not in rl:
                    rl.append(qid)
            revs["resolved"] = rl
            revs["nodes"] = rn
            if not isinstance(revs.get("scopes"), list):
                revs["scopes"] = []

            baseline_warns = self.collect_warnings()
            baseline_counter = Counter(baseline_warns) if baseline_warns is not None else None
            written = []
            try:
                for nid, html in nodes.items():
                    fp = self.src / self.node_files[nid]
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    old = fp.read_text(encoding="utf-8") if fp.exists() else None
                    text = html + "\n"
                    fp.write_text(text, encoding="utf-8")
                    written.append((fp, old, text))
                new_warns = self._new_warnings(baseline_counter)
                if new_warns:
                    raise ValueError("content_quality: 写回引入了 %d 条新的构建警告，本次写回已撤销：%s"
                                     % (len(new_warns), "；".join(new_warns[:4])))
                rev_text = json.dumps(revs, ensure_ascii=False, indent=2) + "\n"
                rev_path.write_text(rev_text, encoding="utf-8")
                written.append((rev_path, old_rev_text, rev_text))
                self.build()
            except Exception as e:
                for fp, old, wrote in reversed(written):
                    try:
                        cur = fp.read_text(encoding="utf-8") if fp.exists() else None
                        if cur != wrote:
                            continue
                        if old is None:
                            if fp.exists():
                                fp.unlink()
                        else:
                            fp.write_text(old, encoding="utf-8")
                    except Exception:
                        pass
                try:
                    self.build()
                except Exception:
                    pass
                if isinstance(e, ValueError):
                    raise
                raise RuntimeError(str(e))
        return {
            "ok": True,
            "rev": rev,
            "kp": kp,
            "nodes": sorted(nodes.keys()),
            "out": str(self.out),
            "size_kb": round(self.out.stat().st_size / 1024.0, 1) if self.out.exists() else 0,
        }


def find_port(start, attempts=25):
    for p in range(start, start + attempts):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", p))
            return p
        except OSError:
            continue
        finally:
            s.close()
    die("no free port in %d..%d" % (start, start + attempts - 1))


def make_handler(bridge):
    class Handler(BaseHTTPRequestHandler):
        server_version = "TutorBridge/2.0"

        def log_message(self, fmt, *args):
            pass

        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Token")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Allow-Local-Network", "true")
            self.send_header("Cache-Control", "no-store")

        def _json(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authed(self):
            tok = self.headers.get("X-Bridge-Token") or ""
            return bool(tok) and secrets.compare_digest(tok, bridge.token)

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path == "/ping":
                if not self._authed():
                    self._json(403, {"ok": False, "error": "invalid token"})
                    return
                argv, mode = resolve_agent_cmd(bridge.agent_cmd, bridge.agent, bridge.profiles_file)
                self._json(200, {
                    "ok": True,
                    "course": bridge.course,
                    "out": bridge.out.name,
                    "url": bridge.url,
                    "agentReady": argv is not None,
                    "agentMode": mode if argv is not None else "",
                    "agentLabel": agent_label_for(mode, bridge.profiles_file) if argv is not None else "",
                    "agentHint": "" if argv is not None else str(mode),
                    "startCmd": bridge.start_cmd,
                    "loginCmd": login_command_for(argv, mode, bridge.auth_file, bridge.profiles_file) if argv is not None else "",
                })
                return
            if path == "/job":
                if not self._authed():
                    self._json(403, {"ok": False, "error": "invalid token"})
                    return
                m = re.search(r"(?:^|&)id=([^&]+)", query)
                jid = m.group(1) if m else ""
                with bridge.jobs_lock:
                    j = bridge.jobs.get(jid)
                if not j:
                    self._json(404, {"ok": False, "error": "job not found"})
                    return
                resp = {"ok": True, "state": j.get("state")}
                for k in ("changed", "rev", "dimension", "note", "error", "errorCode", "hint", "logFile", "agentMode", "loginCmd"):
                    if k in j:
                        resp[k] = j[k]
                self._json(200, resp)
                return
            self._json(404, {"ok": False, "error": "not found"})

        def _read_json(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except Exception:
                length = 0
            if length <= 0 or length > MAX_BODY:
                raise ValueError("invalid body size")
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def do_POST(self):
            path = self.path.split("?", 1)[0]
            if path not in ("/rewrite", "/apply"):
                self._json(404, {"ok": False, "error": "not found"})
                return
            if not self._authed():
                self._json(403, {"ok": False, "error": "invalid token"})
                return
            try:
                payload = self._read_json()
            except Exception as e:
                self._json(400, {"ok": False, "error": "invalid JSON body: %s" % e})
                return
            if path == "/rewrite":
                try:
                    info = bridge.start_rewrite(payload)
                except BridgeOpError as e:
                    self._json(400, {"ok": False, "error": str(e), "errorCode": e.code, "startCmd": bridge.start_cmd})
                    return
                except ValueError as e:
                    self._json(400, {"ok": False, "error": str(e)})
                    return
                except RuntimeError as e:
                    code = 409 if str(e).startswith("busy:") else 500
                    msg = str(e)[6:] if str(e).startswith("busy:") else str(e)
                    self._json(code, {"ok": False, "error": msg})
                    return
                self._json(202, {"ok": True, "job": info["job"], "questionCount": info["questionCount"]})
                return

            with bridge.lock:
                try:
                    res = bridge.apply(payload)
                except ValueError as e:
                    self._json(400, {"ok": False, "error": str(e)})
                    return
                except Exception as e:
                    self._json(500, {"ok": False, "error": str(e)})
                    return
            self._json(200, res)

    return Handler


def run_preflight(src, out, port, agent_cmd=None, agent=None, agent_timeout=600, probe_auth=False, probe_timeout=90, profiles_file=None):
    """Generation-time bridge preflight (no HTML rebuild, no node edits). Prints one JSON line.

    Checks agent CLI resolution + local port availability + whether an existing bridge for this
    same src is already serving. With probe_auth=True, runs a tiny read-only prompt in a temp dir
    to detect auth_required / permission_denied up front, so the skill can ask the user for
    permission / login AT GENERATION TIME instead of later inside the HTML page.
    """
    src = Path(src).resolve()
    argv, mode = resolve_agent_cmd(agent_cmd, agent, profiles_file)
    lbl = agent_label_for(mode, profiles_file) if argv else ""
    tmp_out = Path(out).resolve() if out else src.parent / "tutorial.html"
    start_probe = Bridge(src, tmp_out, port, "", agent_cmd=agent_cmd, agent_timeout=agent_timeout, agent=agent, profiles_file=profiles_file)

    # Port bind test (try preferred port then a few neighbors, same policy as find_port)
    chosen_port = None
    for p in range(port, port + 25):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", p))
            chosen_port = p
            break
        except OSError:
            continue
        finally:
            s.close()

    # Check whether a bridge for THIS src is already responding on preferred port
    already_running = False
    existing_url = ""
    state_file = src / ".ect-bridge.json"
    if state_file.is_file():
        try:
            st = json.loads(state_file.read_text(encoding="utf-8"))
            e_url = str(st.get("url") or "").rstrip("/")
            e_tok = str(st.get("token") or "")
            if e_url.startswith("http://127.0.0.1:") and e_tok:
                req = urllib.request.Request(e_url + "/ping", headers={"X-Bridge-Token": e_tok})
                with urllib.request.urlopen(req, timeout=2) as resp:
                    d = json.loads(resp.read().decode("utf-8"))
                    if d.get("ok"):
                        already_running = True
                        existing_url = e_url
        except Exception:
            pass

    start_cmd = start_probe.start_cmd
    res = {
        "ok": bool(argv) and (chosen_port is not None or already_running),
        "course": start_probe.course,
        "src": str(src),
        "agentReady": bool(argv),
        "agentMode": mode if argv else "",
        "agentLabel": lbl,
        "agentHint": "" if argv else str(mode),
        "loginCmd": login_command_for(argv, mode, src / WORK_DIRNAME / "auth-session.json", profiles_file) if argv else "",
        "startCmd": start_cmd,
        "preferredPort": port,
        "portAvailable": chosen_port is not None,
        "suggestedPort": chosen_port,
        "alreadyRunning": already_running,
        "existingUrl": existing_url,
    }

    if probe_auth:
        if not argv:
            res["probeStatus"] = "agent_missing"
        else:
            try:
                profiles = ap_reg.load_profiles(profiles_file)
            except ValueError:
                profiles = ap_reg.BUILTIN_PROFILES
            custom_probe_ok = bool(profiles.get("custom", {}).get("supports_probe")) or os.environ.get("ECT_PROBE_CUSTOM") == "1"
            if mode == "custom" and not custom_probe_ok:
                res["probeStatus"] = "skipped_custom"
                res["probeMessage"] = "自定义 --agent-cmd 默认不做自动登录探针（可在 agent-profiles JSON 给 custom 设 supports_probe: true 开启）；首次点更新教材时如未登录会弹窗提示。"
                print(json.dumps(res, ensure_ascii=False))
                return
            probe_prompt = "这是一次连接与登录状态自检。请只回复两个字：就绪。不要调用任何工具，不要读写任何文件。"
            probe_stdin = agent_stdin_needed(mode, agent_cmd, profiles_file)
            if probe_stdin:
                pargv = [str(a).replace("{full_prompt}", "").strip() for a in argv]
                pargv = [a for a in pargv if a]
            else:
                sp0 = short_prompt(WORK_DIRNAME + "/prompt.md")
                if any(sp0 in str(a) for a in argv):
                    pargv = [str(a).replace(sp0, probe_prompt) for a in argv]
                elif "{full_prompt}" in str(argv):
                    pargv = [str(a).replace("{full_prompt}", probe_prompt) for a in argv]
                else:
                    pargv = list(argv[:-1]) + [probe_prompt]
            tmp = tempfile.mkdtemp(prefix="ect-preflight-")
            out_txt = ""
            penv = start_probe.child_env(mode)
            if mode == "codebuddy-bundled":
                pen_auth = src / WORK_DIRNAME / "auth-session.json"
                if pen_auth.is_file():
                    penv["CODEBUDDY_AUTH_FILE_PATH"] = str(pen_auth)
            try:
                run_kw = dict(
                    cwd=tmp, env=penv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    timeout=probe_timeout, text=True, encoding="utf-8", errors="replace",
                    creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0),
                )
                if probe_stdin:
                    run_kw["input"] = probe_prompt
                else:
                    run_kw["stdin"] = subprocess.DEVNULL
                cp = subprocess.run(pargv, **run_kw)
                out_txt = (cp.stdout or "").strip()
                if AUTH_RE.search(out_txt):
                    res["probeStatus"] = "auth_required"
                elif PERM_RE.search(out_txt):
                    res["probeStatus"] = "permission_denied"
                elif "就绪" in out_txt:
                    res["probeStatus"] = "ok"
                else:
                    res["probeStatus"] = "unknown"
                res["probeMessage"] = out_txt[-300:]
            except subprocess.TimeoutExpired:
                res["probeStatus"] = "timeout"
                res["probeMessage"] = "探针超过 %d 秒未返回（首次冷启动可能较慢；不阻塞交付，但首次更新请留意弹窗）" % probe_timeout
            except Exception as e:
                res["probeStatus"] = "unknown"
                res["probeMessage"] = str(e)[:300]
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(res, ensure_ascii=False))


def list_agents(profiles_file=None):
    """Print JSON array of built-in + configured agent profiles and local availability."""
    profiles = ap_reg.load_profiles(profiles_file)
    targets = ap_reg.install_targets()
    rows = []
    for k, p in profiles.items():
        if k == "codebuddy-bundled":
            continue
        argv, m0 = resolve_agent_cmd(agent=k, profiles_file=profiles_file)
        bin0 = (p.get("bins") or [p.get("bin_path") or "?"])[0]
        t0 = targets.get(k) or {}
        rows.append({
            "kind": k,
            "label": ap_reg.profile_label(k, profiles),
            "aliases": list(p.get("aliases") or []),
            "available": argv is not None,
            "resolvedMode": m0 if argv else "",
            "argvPreview": ([bin0] + [a for a in (p.get("args") or [])])[:5],
            "loginCommand": (login_command_for(argv, m0, profiles_file=profiles_file) if argv
                             else " ".join([bin0] + list(p.get("login_tail") or []))),
            "userSkillDir": t0.get("user_skill_dir", ""),
            "projectSkillDir": t0.get("project_skill_dir", ""),
        })
    print(json.dumps(rows, ensure_ascii=False, indent=2))


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Local agent bridge: rewrite tutorial nodes on this machine and rebuild HTML.")
    ap.add_argument("--src", default=None, help="source directory containing outline.json")
    ap.add_argument("--out", default=None, help="output HTML path (default: next to src dir)")
    ap.add_argument("--port", type=int, default=8765, help="starting port on 127.0.0.1 (default 8765)")
    ap.add_argument("--agent-cmd", default=None,
                    help="local agent command template; supports {prompt_file} (prompt.md path), {prompt} (short prompt), "
                         "{full_prompt} (inline full text), {stdin} (deliver full prompt on stdin). Without placeholders, "
                         "short prompt is appended as the last argument")
    ap.add_argument("--agent", default=None,
                    help="prefer this agent profile: codebuddy|claude|codex|gemini|kimi|opencode|cursor (aliases accepted; "
                         "or a custom key defined in --agent-profiles; env ECT_AGENT also honored)")
    ap.add_argument("--agent-profiles", default=None,
                    help="optional JSON file adding/overriding agent profiles (env ECT_AGENT_PROFILES or ~/.exam-cram-tutor/agents.json also read)")
    ap.add_argument("--list-agents", action="store_true", help="print supported agent profiles + local availability as JSON and exit")
    ap.add_argument("--agent-timeout", type=int, default=600, help="seconds before killing the local agent run (default 600)")
    ap.add_argument("--preflight", action="store_true", help="check bridge/agent/port readiness at generation time and print JSON (does not start server or rebuild HTML)")
    ap.add_argument("--probe-auth", action="store_true", help="with --preflight: run a minimal read-only agent call to detect auth/login requirement up front")
    ap.add_argument("--probe-timeout", type=int, default=90, help="seconds to wait for --probe-auth before reporting timeout (default 90)")
    args = ap.parse_args()

    if args.list_agents:
        try:
            list_agents(args.agent_profiles)
        except ValueError as e:
            die(str(e))
        return

    if not args.src:
        ap.error("--src is required (unless --list-agents is given)")

    if args.preflight:
        run_preflight(args.src, args.out, args.port, agent_cmd=args.agent_cmd, agent=args.agent,
                      agent_timeout=args.agent_timeout, probe_auth=args.probe_auth, probe_timeout=args.probe_timeout,
                      profiles_file=args.agent_profiles)
        return

    src = Path(args.src).resolve()
    outline = json.loads((src / "outline.json").read_text(encoding="utf-8"))
    total = len(collect_nodes(outline))
    course = outline.get("course") or "课程"
    out = Path(args.out).resolve() if args.out else (src.parent / (re.sub(r'[\\/:*?"<>|\s]+', "-", str(course)) + "-期末速成教程.html"))

    port = find_port(args.port)
    token = secrets.token_urlsafe(16)
    bridge = Bridge(src, out, port, token, agent_cmd=args.agent_cmd, agent_timeout=args.agent_timeout, agent=args.agent,
                    profiles_file=args.agent_profiles)
    try:
        bridge.build()
    except Exception as e:
        die(str(e))
    argv, mode = resolve_agent_cmd(args.agent_cmd, args.agent, args.agent_profiles)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(bridge))
    print("Tutor bridge running: %s" % bridge.url, flush=True)
    print("  course: %s | nodes: %d" % (bridge.course, total), flush=True)
    print("  src: %s" % src, flush=True)
    print("  out: %s" % out, flush=True)
    print("  local agent: %s [%s] (%s)" % (agent_label_for(mode, args.agent_profiles), mode, " ".join(argv[:4]) + " ..." if argv else str(mode)), flush=True)
    if argv is None:
        print("  WARNING: no local agent CLI found. The page will show a dialog asking for --agent-cmd.", flush=True)
    print("  Keep this window open while you study; Ctrl+C to stop.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nBridge stopped.", flush=True)
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
