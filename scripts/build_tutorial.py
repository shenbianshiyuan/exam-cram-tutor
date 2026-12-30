#!/usr/bin/env python3
"""
Build a single self-contained interactive exam-cram tutorial HTML.

Inputs : <src>/outline.json (knowledge tree + pages), <src>/revisions.json (optional),
         <src>/pages/*.html, <src>/nodes/*.html
Output : one offline HTML file (default: <src>/../<course>-期末速成教程.html)

Usage:
    python build_tutorial.py --src <src_dir> [--out <output.html>]
"""
import argparse
import html
import json
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "template.html"
MATHJAX_CDN_URL = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"
MATHJAX_CDN_SRI = "sha384-KKWa9jJ1MZvssLeOoXG6FiOAZfAgmzsIIfw8BXwI9+kYm0lPCbC6yTQPBC00F1/L"
IMP_LABEL = {3: "必考", 2: "高频", 1: "常规", 0: "了解"}
STARS_FALLBACK = {3: 5, 2: 4, 1: 2, 0: 1}


def stars_of(n):
    """1..5 importance stars; explicit 'stars' wins, otherwise derived from legacy 'importance'."""
    st = n.get("stars")
    if isinstance(st, int) and not isinstance(st, bool) and 1 <= st <= 5:
        return st
    return STARS_FALLBACK.get(n.get("importance"))
MODE_LABEL = {"skim": "速览", "deep": "加强"}
MODE_TITLE = {"skim": "速览：基础已会，只留核心结论与考法", "deep": "加强：按零基础细讲"}
TILT_LABEL = {"calc": "计算型", "recite": "背诵型"}
ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
SUBJECT_TYPES = ("stem", "humanities", "mixed")
MODE_VALUES = ("skim", "standard", "deep")
TILT_VALUES = ("calc", "recite")
TARGET_VALUES = ("pass", "mid", "high")
MAX_NODE_DEPTH = 4
MAP_ID = "tree-map"
MAP_TITLE = "知识树地图"
DROP_ID = "dropped"
DROP_TITLE = "放弃清单"
VOID_TAGS = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "param", "source", "track", "wbr"}


class _BalanceChecker(HTMLParser):
    """Light tag-balance checker: catches unclosed tags that would make the browser reparent kp blocks."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.stack = []
        self.problems = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID_TAGS:
            return
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        return

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.problems.append("extra </%s>" % tag)
            return
        if self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.problems.append("unclosed <%s>" % self.stack.pop())
            if self.stack:
                self.stack.pop()
        else:
            self.problems.append("stray </%s>" % tag)


def fragment_tag_problems(txt):
    c = _BalanceChecker()
    try:
        c.feed(txt)
        c.close()
    except Exception:
        return []
    probs = list(c.problems)
    for t in c.stack:
        probs.append("unclosed <%s>" % t)
    return probs[:4]


class _DivClassParser(HTMLParser):
    """Collect complete inner HTML of every top-level div carrying `cls`."""

    def __init__(self, cls):
        HTMLParser.__init__(self, convert_charrefs=False)
        self.cls = cls
        self.depth = 0
        self.capturing = False
        self.buf = []
        self.blocks = []

    def handle_starttag(self, tag, attrs):
        if not self.capturing and tag == "div" and self.cls in (dict(attrs).get("class") or "").split():
            self.capturing = True
            self.depth = 1
            self.buf = []
        elif self.capturing:
            self.buf.append(self.get_starttag_text())
            if tag not in VOID_TAGS:
                self.depth += 1

    def handle_startendtag(self, tag, attrs):
        if self.capturing:
            self.buf.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if not self.capturing:
            return
        if tag not in VOID_TAGS:
            self.depth -= 1
            if self.depth <= 0:
                self.blocks.append("".join(self.buf))
                self.capturing = False
                self.depth = 0
                return
        self.buf.append("</%s>" % tag)

    def handle_data(self, data):
        if self.capturing:
            self.buf.append(data)

    def handle_entityref(self, name):
        if self.capturing:
            self.buf.append("&%s;" % name)

    def handle_charref(self, name):
        if self.capturing:
            self.buf.append("&#%s;" % name)


def div_blocks(fragment, cls):
    p = _DivClassParser(cls)
    p.feed(fragment or "")
    p.close()
    return p.blocks


# ---------------------------------------------------------------------------
# Shared node/fragment structure & pedagogy checks (also used by tutor_bridge.py)
# ---------------------------------------------------------------------------

FRAGMENT_FORBIDDEN_TAGS = frozenset({
    "script", "style", "iframe", "object", "embed", "html", "head", "body", "link", "meta", "form",
})
NODE_FORBIDDEN_TAGS = frozenset({"h1", "h2", "h3", "a", "button", "img"})
NODE_ALLOWED_CLASSES = frozenset({
    "def", "quote", "usage", "sym", "plain", "term", "term-hd", "qline", "clause", "qformula",
    "memlist", "mem-tag", "fml", "formula", "formula-note", "terms", "theorem", "proof",
    "proof-body", "steps", "grid2", "past-q", "pq-src", "pq-q", "quiz-item", "quiz-q", "qn",
    "quiz-a", "answer", "ans-key", "q-opts", "badge", "soft", "warm",
})
# Safe inline SVG for visual explanations inside .plain / .term (no scripts, links, images or styles).
SVG_ALLOWED_TAGS = frozenset({
    "svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon", "text", "tspan",
})
SVG_ALLOWED_ATTRS = frozenset({
    "viewbox", "width", "height", "x", "y", "cx", "cy", "r", "rx", "ry", "x1", "y1", "x2", "y2",
    "dx", "dy", "points", "d", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
    "stroke-dasharray", "transform", "text-anchor", "font-size", "dominant-baseline", "aria-label", "role",
})
# Default budgets only enforce a minimum information floor; upper bound None = no cap.
# Courses may override per-mode [min, max_or_null] via outline.json "wordBudgets".
WORD_BUDGETS = {"skim": (80, None), "standard": (200, None), "deep": (300, None)}


def resolve_word_budgets(outline):
    """Return effective {mode: (lo, hi_or_None)} merging optional outline.wordBudgets."""
    budgets = dict(WORD_BUDGETS)
    raw = outline.get("wordBudgets")
    if raw is None:
        return budgets
    if not isinstance(raw, dict):
        raise BuildError('outline.wordBudgets must be an object like {"standard": [200, 750]}')
    for key, val in raw.items():
        if key not in budgets:
            raise BuildError("outline.wordBudgets has unknown mode %r (allowed: skim/standard/deep)" % key)
        if not isinstance(val, (list, tuple)) or len(val) != 2:
            raise BuildError("outline.wordBudgets[%r] must be [min, max_or_null]" % key)
        lo, hi = val
        if not isinstance(lo, int) or isinstance(lo, bool) or lo < 0:
            raise BuildError("outline.wordBudgets[%r][0] must be a non-negative integer" % key)
        if hi is not None and (not isinstance(hi, int) or isinstance(hi, bool) or hi < lo):
            raise BuildError("outline.wordBudgets[%r][1] must be null or an integer >= min" % key)
        budgets[key] = (lo, hi)
    return budgets


class _HTreeNode(object):
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []
        self.parent = parent


class _TreeBuilder(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.root = _HTreeNode("#root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _HTreeNode(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = _HTreeNode(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_fragment_tree(txt):
    p = _TreeBuilder()
    p.feed(txt or "")
    p.close()
    return p.root


def _el_children(node):
    return [c for c in node.children if isinstance(c, _HTreeNode)]


def _has_cls(node, cls):
    return cls in (node.attrs.get("class") or "").split()


def _iter_nodes(root):
    for ch in _el_children(root):
        yield ch
        for sub in _iter_nodes(ch):
            yield sub


def _nodes_with_class(root, cls):
    return [n for n in _iter_nodes(root) if _has_cls(n, cls)]


def _plain_text(node, skip_classes=(), skip_tags=()):
    all_skip_tags = tuple(skip_tags) + ("svg", "script", "style")
    if node is None or node.tag in all_skip_tags:
        return ""
    if node.tag == "details" and _has_cls(node, "proof"):
        return ""
    if any(c in skip_classes for c in (node.attrs.get("class") or "").split()):
        return ""
    parts = []

    def rec(n):
        for ch in n.children:
            if isinstance(ch, str):
                parts.append(ch)
            elif ch.tag in all_skip_tags:
                continue
            elif ch.tag == "details" and _has_cls(ch, "proof"):
                continue
            elif any(c in skip_classes for c in (ch.attrs.get("class") or "").split()):
                continue
            else:
                parts.append(" ")
                rec(ch)
                parts.append(" ")
    rec(node)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def count_kp_words(fragment):
    """Deterministic knowledge-point minimum-information count.

    Scope: everything before the first top-level .past-q / .quiz-item (i.e. the
    knowledge-point block: terms + concept link + memlist + optional derivation
    block, including term titles, quotes, symbols and text examples). Excludes
    <details class="proof">, <svg>, <table> and <div class="formula"> subtrees so
    step-by-step tables and display formulas do not eat the prose budget.
    Counts each CJK character as 1 and each contiguous ASCII alphanumeric run
    ([A-Za-z0-9]+) as 1 after stripping LaTeX commands (\frac etc.).
    """
    root = parse_fragment_tree(fragment)
    pieces = []
    for ch in _el_children(root):
        if _has_cls(ch, "past-q") or _has_cls(ch, "quiz-item"):
            break
        pieces.append(_plain_text(ch, skip_classes=("formula",), skip_tags=("table",)))
    text = re.sub(r"\\[a-zA-Z]+\*?", " ", " ".join(pieces))
    cjk = len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", text))
    runs = len(re.findall(r"[A-Za-z0-9]+", text))
    return cjk + runs


def _validate_svg_subtree(root):
    errors = []

    def walk(node, in_svg):
        now_svg = in_svg or node.tag == "svg"
        if now_svg:
            if node.tag not in SVG_ALLOWED_TAGS:
                errors.append("SVG 内不允许的标签 <%s>（只允许基础图形与文字标签）" % node.tag)
            for k, v in node.attrs.items():
                kl = k.lower()
                if kl.startswith("on") or kl not in SVG_ALLOWED_ATTRS:
                    errors.append("SVG 元素 <%s> 含不允许的属性 %s" % (node.tag, k))
                elif isinstance(v, str) and re.search(r"javascript:|url\(\s*[\"']?\s*(?:https?:)?//", v, re.I):
                    errors.append("SVG 属性 %s 含外部或不安全引用" % k)
        for ch in _el_children(node):
            walk(ch, now_svg)
    walk(root, False)
    return errors


def fragment_hard_errors(txt, kind="node"):
    """Structural/safety errors that fail ordinary builds (BuildError / exit 1)."""
    cur = (txt or "").strip()
    if not cur:
        return [] if kind != "node" else ["节点内容为空"]
    errors = []
    root = parse_fragment_tree(cur)
    tags = set(n.tag for n in _iter_nodes(root))
    bad_tags = sorted(tags & FRAGMENT_FORBIDDEN_TAGS)
    if bad_tags or re.search(r"<\s*(?:script|style|iframe|object|embed|html|head|body|link|meta|form)\b", cur, re.I):
        errors.append("包含禁用标签（%s）" % (", ".join(bad_tags) or "script/style 等"))
    on_attrs = [k for n in _iter_nodes(root) for k in n.attrs if k.lower().startswith("on") and len(k) > 2]
    if on_attrs or re.search(r"\son\w+\s*=", cur, re.I):
        errors.append("包含 on* 事件处理属性")
    probs = fragment_tag_problems(cur)
    if probs:
        errors.append("HTML 标签未闭合/错配（%s）" % "; ".join(probs))
    for m in re.finditer(r"\$\$([\s\S]*?)\$\$|\$([^$\n]+?)\$", cur):
        tex = m.group(1) if m.group(1) is not None else m.group(2)
        bad = sorted({hex(ord(c)) for c in tex if ord(c) < 32 and c not in ("\n", "\r")})
        if bad:
            errors.append("公式内包含控制字符（%s）：LaTeX 反斜杠被转义损坏，须以原始字符串写标准 LaTeX" % ", ".join(bad))
            break
    if kind == "node":
        nbad = sorted(tags & NODE_FORBIDDEN_TAGS)
        if nbad:
            errors.append("节点包含禁用标签：%s" % ", ".join("<%s>" % t for t in nbad))
        classes = set()
        for n in _iter_nodes(root):
            classes.update((n.attrs.get("class") or "").split())
        bad_cls = sorted(c for c in classes if c not in NODE_ALLOWED_CLASSES)
        if bad_cls:
            errors.append("节点包含白名单外 class：%s" % ", ".join(bad_cls[:10]))
    errors.extend(_validate_svg_subtree(root))

    for cls, label in (("past-q", "真题"), ("quiz-item", "自测/模拟题")):
        for i, blk in enumerate(_nodes_with_class(root, cls), 1):
            has_details = any(n.tag == "details" and _has_cls(n, "quiz-a") for n in _iter_nodes(blk))
            has_ans = bool(_nodes_with_class(blk, "ans-key"))
            if not (has_details and has_ans):
                errors.append("%s #%d 缺少 details.quiz-a > .answer 与 span.ans-key 答案块" % (label, i))

    for opts in [n for n in _iter_nodes(root) if n.tag == "ol" and _has_cls(n, "q-opts")]:
        n_li = len([c for c in _el_children(opts) if c.tag == "li"])
        ma = opts.attrs.get("data-answer")
        ans = re.sub(r"[^A-Z]", "", str(ma or "").upper())
        if ma is None or not ans or n_li == 0 or any(ord(ch) - 65 >= n_li for ch in set(ans)):
            errors.append(".q-opts data-answer=%r 缺失或越界（共 %d 个选项）" % (ma, n_li))
    return errors


def _is_concept_link_p(node):
    return node.tag == "p" and ("概念联系" in _plain_text(node)[:12])


def _term_structure_warnings(terms_node, rel):
    warns = []
    terms_kids = [c for c in terms_node.children if isinstance(c, _HTreeNode)]
    term_blocks = [c for c in terms_kids if _has_cls(c, "term")]
    if not term_blocks:
        warns.append("%s: .terms 内没有 .term 名词块（若零新名词请整体省略 .terms）" % rel)
    for ti, tb in enumerate(term_blocks, 1):
        expected = ["term-hd", "quote", "sym", "plain"]
        positions = []
        counts = []
        for name in expected:
            found = [idx for idx, c in enumerate(_el_children(tb)) if _has_cls(c, name)]
            positions.append(found[0] if found else -1)
            counts.append(len(found))
        if counts != [1, 1, 1, 1] or positions != sorted(positions):
            warns.append("%s: .term #%d 块内须按 term-hd → quote → sym → plain 顺序各出现一次（示例/图示放在 .plain 内或其后）" % (rel, ti))
    return warns


def fragment_teaching_warnings(txt, kind, rel, mode="standard", word_budgets=None):
    """Pedagogical / style warnings: non-blocking in normal build, blocked by --strict."""
    warnings = []
    cur = (txt or "").strip()
    if not cur:
        warnings.append("%s: fragment is empty" % rel)
        return warnings
    if "{{" in cur:
        warnings.append("%s: fragment contains '{{' (possible unreplaced placeholder)" % rel)
    if kind != "node" and re.search(r"<h1[\s>]", cur, re.I):
        warnings.append("%s: fragment contains <h1> (page title is auto-generated)" % rel)

    root = parse_fragment_tree(cur)
    for opts in [n for n in _iter_nodes(root) if n.tag == "ol" and _has_cls(n, "q-opts")]:
        ma = str(opts.attrs.get("data-answer") or "").upper()
        ans = re.sub(r"[^A-Z]", "", ma)
        if len(set(ans)) > 1 and opts.attrs.get("data-multi") != "1":
            warnings.append('%s: .q-opts data-answer=%r 是多选但未写 data-multi="1"（前端已兜底为多选，仍建议补齐）' % (rel, ans))

    for m in re.finditer(r'<span\b[^>]*\bclass="[^"]*\b(?:ans-key|pq-key)\b[^"]*"[^>]*>([\s\S]*?)</span>', cur, re.I):
        inner_txt = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        visual_len = len(re.sub(r"\\[a-zA-Z]+", "x", inner_txt))
        if "pq-key" in m.group(0):
            warnings.append("%s: 不要使用旧胶囊 .pq-key，统一用 span.ans-key" % rel)
        if visual_len > 90 or "采分点" in inner_txt:
            warnings.append("%s: .ans-key 包的内容过长（%d 视觉字符），只包最终答案、解析另起 <p>" % (rel, visual_len))
    for ak in _nodes_with_class(root, "ans-key"):
        p = ak.parent
        if p is not None and p.tag == "p":
            other = _plain_text(p).replace(_plain_text(ak), "", 1).strip()
            if other:
                warnings.append("%s: 解析/说明不要跟在 .ans-key 所在的同一个 <p> 里，请另起 <p>解析：…</p>" % rel)
                break

    if kind == "node":
        past_blocks = div_blocks(cur, "past-q")
        quiz_blocks = div_blocks(cur, "quiz-item")
        if not (1 <= len(past_blocks) <= 2):
            warnings.append("%s: node must contain 1-2 top-level .past-q blocks, found %d" % (rel, len(past_blocks)))
        q_range = {"skim": (1, 2), "standard": (2, 3), "deep": (3, 4)}.get(mode, (2, 3))
        if not (q_range[0] <= len(quiz_blocks) <= q_range[1]):
            warnings.append("%s: mode=%s expects %d-%d self-test .quiz-item blocks, found %d"
                            % (rel, mode, q_range[0], q_range[1], len(quiz_blocks)))

        top_els = [c for c in _el_children(root) if _plain_text(c) or c.tag in ("ol", "div", "svg")]
        terms_nodes = [n for n in top_els if _has_cls(n, "terms")]
        cl_ps = [n for n in top_els if _is_concept_link_p(n)]
        mem_ols = [n for n in top_els if n.tag == "ol" and _has_cls(n, "memlist")]
        first_past_idx = next((i for i, n in enumerate(top_els) if _has_cls(n, "past-q")), None)
        first_quiz_idx = next((i for i, n in enumerate(top_els) if _has_cls(n, "quiz-item")), None)

        if len(terms_nodes) > 1:
            warnings.append("%s: 一个节点最多一个顶层 .terms 容器" % rel)
        if top_els:
            first = top_els[0]
            expected_first_terms = bool(terms_nodes)
            if expected_first_terms and not _has_cls(first, "terms"):
                warnings.append("%s: 知识点正文应以 .terms 开头，不要加开场导语或前置补丁段" % rel)
            elif not expected_first_terms and not _is_concept_link_p(first):
                warnings.append("%s: 零新名词省略 .terms 时，知识点正文应从概念联系段开始" % rel)
        else:
            warnings.append("%s: 知识点正文为空（需概念联系与必记清单）" % rel)

        if terms_nodes:
            warnings.extend(_term_structure_warnings(terms_nodes[0], rel))
        if not cl_ps:
            warnings.append("%s: 缺少第②段概念联系 <p><strong>概念联系</strong>：…</p>" % rel)
        if not mem_ols:
            warnings.append("%s: 缺少第③段必记清单 <ol class=\"memlist\">" % rel)
        # Relative order checks among present anchors
        order_anchors = []
        if terms_nodes:
            order_anchors.append(("terms", top_els.index(terms_nodes[0])))
        if cl_ps:
            order_anchors.append(("概念联系", top_els.index(cl_ps[0])))
        if mem_ols:
            order_anchors.append(("必记", top_els.index(mem_ols[0])))
        if first_past_idx is not None:
            order_anchors.append(("真题", first_past_idx))
        if first_quiz_idx is not None:
            order_anchors.append(("自测", first_quiz_idx))
        indices = [pos for _, pos in order_anchors]
        if indices != sorted(indices):
            warnings.append("%s: 三块与四段式顺序错误，应为 名词(如有) → 概念联系 → 必记 → 真题 → 自测" % rel)

        cut = min([i for i in (first_past_idx, first_quiz_idx) if i is not None] or [len(top_els)])
        teach_text = " ".join(_plain_text(e) for e in top_els[:cut])
        for kw in ("显然", "易知", "同理可得", "直接得"):
            if kw in teach_text:
                warnings.append("%s: 讲解段出现跳步词「%s」；须写清这一步的理由，不能跳过推理" % (rel, kw))

        wc = count_kp_words(cur)
        budgets = word_budgets or WORD_BUDGETS
        lo, hi = budgets.get(mode, budgets.get("standard", (200, None)))
        if wc < lo:
            warnings.append("%s: 知识点字数 %d 低于 %s 下限 %d 字（不含真题/自测/折叠证明/SVG/表格/独立公式框）"
                            % (rel, wc, mode, lo))
        elif hi is not None and wc > hi:
            warnings.append("%s: 知识点字数 %d 超出 %s 上限 %d 字（区间 %d–%d；不含真题/自测/折叠证明/SVG/表格/独立公式框）"
                            % (rel, wc, mode, hi, lo, hi))

        for pq in _nodes_with_class(root, "pq-src"):
            stxt = _plain_text(pq)
            if "仿写" in stxt and re.search(r"(?:19|20)\d{2}", stxt):
                warnings.append("%s: 仿写来源 .pq-src 不应包含年份（写「仿写 · 题型」即可，不编年份/校名/卷别）" % rel)
    return warnings


class BuildError(Exception):
    pass


class _Missing(object):
    pass


MISSING = _Missing()


def esc(v):
    return html.escape(str(v), quote=True)


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", str(name)).strip("_") or "course"


def _pts_number(v):
    """Parse a score value like 20 / "20 分" / "2–4 分" first number; None when not numeric."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        try:
            f = float(v)
        except Exception:
            return None
        return f if f == f and f not in (float("inf"), float("-inf")) else None
    if isinstance(v, str):
        m = re.search(r"-?\d+(?:\.\d+)?", v)
        if m:
            try:
                return float(m.group(0))
            except Exception:
                return None
    return None


THEME_FONT_SPECS = {
    # key: (default, min, max, kind)
    "bodyFontSize": (17.5, 12, 28, "px"),
    "questionFontSize": (17.5, 12, 28, "px"),
    "answerFontSize": (16.5, 12, 28, "px"),
    "tableFontSize": (16, 12, 26, "px"),
    "formulaFontSize": (19, 13, 30, "px"),
    "lineHeight": (1.85, 1.4, 2.4, ""),
}
THEME_COLOR_VARS = {
    "bg": "--bg",
    "panel": "--panel",
    "ink": "--ink",
    "muted": "--muted",
    "line": "--line",
    "brand": "--brand",
    "brandInk": "--brand-ink",
    "brandSoft": "--brand-soft",
    "codeBg": "--code-bg",
    "warm": "--warm",
    "sky": "--sky",
    "hot": "--hot",
    "good": "--good",
}
_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_RGB_COLOR_RE = re.compile(r"^rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(?:,\s*(?:0?\.\d+|1(?:\.0)?)\s*)?\)$")


def _fmt_num(v):
    return ("%g" % v)


def build_theme_css(theme):
    """Optional outline.json['theme'] override -> extra <style> block.

    Empty / omitted theme returns '' so the default template keeps the exact
    built-in colors and font sizes unchanged. Raises BuildError on invalid values
    so the local agent gets an actionable message and fixes outline.json.
    """
    if theme is None:
        return ""
    if not isinstance(theme, dict):
        raise BuildError("outline.theme must be an object (or omitted)")
    if not theme:
        return ""
    allowed_top = set(THEME_FONT_SPECS) | {"colors", "darkColors"}
    unknown = [k for k in theme if k not in allowed_top]
    if unknown:
        raise BuildError("outline.theme unknown keys: %s (allowed: %s)" % (", ".join(sorted(unknown)), ", ".join(sorted(allowed_top))))

    vals = {}
    for key, (dflt, mn, mx, kind) in THEME_FONT_SPECS.items():
        raw = theme.get(key, dflt)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise BuildError("outline.theme.%s must be a number (%s..%s)" % (key, mn, mx))
        f = float(raw)
        if f < mn or f > mx:
            raise BuildError("outline.theme.%s=%s out of range [%s, %s]" % (key, raw, mn, mx))
        vals[key] = f
    if "questionFontSize" not in theme and "bodyFontSize" in theme:
        vals["questionFontSize"] = vals["bodyFontSize"]

    def parse_colors(obj, field_name):
        if obj is None:
            return []
        if not isinstance(obj, dict):
            raise BuildError("outline.theme.%s must be an object of color names -> hex/rgb values" % field_name)
        pairs = []
        for k, v in obj.items():
            if k not in THEME_COLOR_VARS:
                raise BuildError("outline.theme.%s unknown color key %r (allowed: %s)" % (field_name, k, ", ".join(sorted(THEME_COLOR_VARS))))
            if not isinstance(v, str) or not (_HEX_COLOR_RE.match(v.strip()) or _RGB_COLOR_RE.match(v.strip())):
                raise BuildError("outline.theme.%s.%s invalid color value %r (use #rrggbb or rgb()/rgba())" % (field_name, k, v))
            pairs.append("%s:%s" % (THEME_COLOR_VARS[k], v.strip()))
        return pairs

    root_vars = parse_colors(theme.get("colors"), "colors")
    dark_vars = parse_colors(theme.get("darkColors"), "darkColors")

    rules = []
    # Only emit rules for keys explicitly customized (or bodyFontSize coupling), keeping default untouched
    body_set = any(k in theme for k in ("bodyFontSize", "lineHeight"))
    if body_set:
        rules.append("body{font-size:%spx;line-height:%s}" % (_fmt_num(vals["bodyFontSize"]), _fmt_num(vals["lineHeight"])))
    q_set = ("questionFontSize" in theme) or ("bodyFontSize" in theme)
    if q_set:
        rules.append(".past-q .pq-q,.quiz-q{font-size:%spx}" % _fmt_num(vals["questionFontSize"]))
    if "answerFontSize" in theme:
        rules.append(".q-opts li,.past-q .pq-a,.answer{font-size:%spx}" % _fmt_num(vals["answerFontSize"]))
    if "tableFontSize" in theme:
        rules.append(".page table{font-size:%spx}" % _fmt_num(vals["tableFontSize"]))
    if "formulaFontSize" in theme:
        rules.append(".formula{font-size:%spx}" % _fmt_num(vals["formulaFontSize"]))

    css_parts = []
    if root_vars:
        css_parts.append(":root{%s}" % ";".join(root_vars))
    if dark_vars:
        css_parts.append("@media (prefers-color-scheme: dark){:root{%s}}" % ";".join(dark_vars))
    css_parts.extend(rules)
    if not css_parts:
        return ""
    return '<style id="ect-theme-overrides">\n' + "\n".join(css_parts) + "\n</style>"


def build(src, out=None, bridge_url=None, bridge_token=None, bridge_start_cmd=None, bridge_agent_label=None, no_bridge=False, write=True):
    src = Path(src).resolve()
    outline_path = src / "outline.json"
    if not outline_path.exists():
        raise BuildError("outline.json not found in " + str(src))
    if not TEMPLATE.exists():
        raise BuildError("template not found: " + str(TEMPLATE))

    try:
        outline = json.loads(outline_path.read_text(encoding="utf-8"))
    except Exception as e:
        raise BuildError("outline.json is not valid JSON: %s" % e)
    if not isinstance(outline, dict):
        raise BuildError("outline.json root must be an object")

    warnings = []
    errors = []

    course = str(outline.get("course") or "").strip()
    if not course:
        raise BuildError("outline.json requires a non-empty 'course'")

    subject = outline.get("subjectType", MISSING)
    if subject is MISSING:
        warnings.append("subjectType missing; defaulting to 'stem'")
        subject = "stem"
    if subject not in SUBJECT_TYPES:
        raise BuildError("subjectType must be one of %s, got %r" % (SUBJECT_TYPES, subject))

    target = outline.get("targetScore", "mid")
    if target not in TARGET_VALUES:
        raise BuildError("targetScore must be one of %s, got %r" % (TARGET_VALUES, target))

    rewrite_depth = outline.get("rewriteDepth", 2)
    if not isinstance(rewrite_depth, int) or isinstance(rewrite_depth, bool) or not (0 <= rewrite_depth <= MAX_NODE_DEPTH):
        raise BuildError("rewriteDepth must be an integer between 0 and %d" % MAX_NODE_DEPTH)

    word_budgets = resolve_word_budgets(outline)

    dropped = outline.get("dropped", [])
    if not isinstance(dropped, list):
        raise BuildError("dropped must be a list")
    for di, dit in enumerate(dropped):
        if not isinstance(dit, dict):
            warnings.append("dropped[%d] should be an object with title/reason/evidence" % di)
        else:
            if not (str(dit.get("title") or "").strip() and str(dit.get("reason") or "").strip() and str(dit.get("evidence") or "").strip()):
                warnings.append("dropped[%d]: requires non-empty title, reason and evidence" % di)
            if dit.get("note") is not None and not isinstance(dit.get("note"), str):
                warnings.append("dropped[%d].note should be a short background string (or omitted)" % di)

    pages = outline.get("pages")
    if not isinstance(pages, list) or not pages:
        raise BuildError("outline.json requires a non-empty 'pages' list")

    rev_path = src / "revisions.json"
    if rev_path.exists():
        try:
            revisions = json.loads(rev_path.read_text(encoding="utf-8"))
        except Exception as e:
            raise BuildError("revisions.json is not valid JSON: %s" % e)
        if not isinstance(revisions, dict):
            raise BuildError("revisions.json root must be an object")
    else:
        revisions = {}
    rev_nodes = revisions.get("nodes") if isinstance(revisions.get("nodes"), dict) else {}
    resolved = revisions.get("resolved") if isinstance(revisions.get("resolved"), list) else []

    # ---------- validate pages & nodes ----------
    seen_ids = set()
    chapters = {}
    chapter_ids = []
    all_nodes = []
    frag_files = []      # (rel, kind) kind: docs|node

    def check_id(pid, where):
        if not isinstance(pid, str) or not ID_RE.match(pid):
            errors.append("%s: invalid id %r (use letters, digits, _ or -)" % (where, pid))
            return False
        if pid in seen_ids:
            errors.append("%s: duplicate id %r" % (where, pid))
            return False
        seen_ids.add(pid)
        return True

    def check_freq(v, where):
        if v is not None and not isinstance(v, str):
            errors.append("%s: freq must be a string" % where)

    def check_stars(v, where):
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not (1 <= v <= 5)):
            errors.append("%s: stars must be an integer 1..5" % where)

    def walk_nodes(children, ch, depth, ancestors):
        if depth > MAX_NODE_DEPTH:
            errors.append("%s: node nesting exceeds %d levels" % (ch["id"], MAX_NODE_DEPTH))
            return
        for i, node in enumerate(children):
            if not isinstance(node, dict):
                errors.append("%s children[%d]: node must be an object" % (ch["id"], i))
                continue
            nid = node.get("id")
            where = "node %r" % (nid,)
            if not check_id(nid, where):
                continue
            if not node.get("title"):
                errors.append("%s: missing title" % where)
            if not node.get("file"):
                errors.append("%s: missing file" % where)
            imp = node.get("importance")
            if imp is not None and (not isinstance(imp, int) or isinstance(imp, bool) or not (0 <= imp <= 3)):
                errors.append("%s: importance must be 0..3" % where)
            mode = node.get("mode", "standard")
            if mode not in MODE_VALUES:
                errors.append("%s: mode must be one of %s" % (where, MODE_VALUES))
            tilt = node.get("tilt")
            if tilt is not None and tilt not in TILT_VALUES:
                errors.append("%s: tilt must be calc|recite" % where)
            hard = node.get("hard", False)
            if not isinstance(hard, bool):
                errors.append("%s: hard must be true/false" % where)
            check_freq(node.get("freq"), where)
            check_stars(node.get("stars"), where)
            npr = node.get("prereq")
            if npr is not None and (not isinstance(npr, list) or any(not isinstance(x, str) for x in npr)):
                errors.append("%s: prereq must be a list of node id strings" % where)
            if node.get("file"):
                frag_files.append((node["file"], "node"))
                if not (src / node["file"]).exists():
                    errors.append("%s: fragment file missing: %s" % (where, node["file"]))
            info = {
                "node": node, "chapter_id": ch["id"], "depth": depth,
                "ancestors": list(ancestors), "path": " › ".join([ch["title"]] + list(ancestors)),
            }
            all_nodes.append(info)
            kids = node.get("children") or []
            if not isinstance(kids, list):
                errors.append("%s: children must be a list" % where)
                kids = []
            walk_nodes(kids, ch, depth + 1, ancestors + [node.get("title") or nid])

    for i, p in enumerate(pages):
        if not isinstance(p, dict):
            errors.append("pages[%d]: must be an object" % i)
            continue
        kind = p.get("kind") or ("chapter" if p.get("children") else "doc")
        if kind not in ("doc", "chapter"):
            errors.append("pages[%d]: kind must be doc|chapter" % i)
            continue
        p["_kind"] = kind
        pid = p.get("id")
        where = "%s %r" % (kind, pid)
        if not check_id(pid, where):
            continue
        if not p.get("title"):
            errors.append("%s: missing title" % where)
        if kind == "doc":
            if not p.get("file"):
                errors.append("%s: missing file" % where)
            else:
                frag_files.append((p["file"], "docs"))
                if not (src / p["file"]).exists():
                    errors.append("%s: fragment file missing: %s" % (where, p["file"]))
        else:
            chapters[pid] = p
            chapter_ids.append(pid)
            imp = p.get("importance")
            if imp is not None and (not isinstance(imp, int) or isinstance(imp, bool) or not (0 <= imp <= 3)):
                errors.append("%s: importance must be 0..3" % where)
            tilt = p.get("tilt")
            if tilt is not None and tilt not in TILT_VALUES:
                errors.append("%s: tilt must be calc|recite" % where)
            check_freq(p.get("freq"), where)
            check_stars(p.get("stars"), where)
            if subject == "mixed" and not tilt:
                warnings.append("%s: subjectType is mixed but chapter has no tilt" % where)
            if p.get("intro"):
                warnings.append("%s: chapter 'intro' is no longer used (chapters start directly with knowledge points); ignored" % where)
            kids = p.get("children") or []
            if not isinstance(kids, list) or not kids:
                warnings.append("%s: chapter has no knowledge-point children" % where)
                kids = []
            walk_nodes(kids, p, 1, [])

    for p in pages:
        if p.get("_kind") != "chapter":
            continue
        cpr = p.get("prereq")
        if cpr is not None and not isinstance(cpr, list):
            warnings.append("%s: prereq should be a list of chapter ids" % p["id"])
            continue
        for q in (cpr or []):
            if q not in chapters:
                warnings.append("%s: unknown prereq id %r" % (p["id"], q))

    all_node_id_set = set(a["node"]["id"] for a in all_nodes)
    for a in all_nodes:
        nid = a["node"]["id"]
        for q in (a["node"].get("prereq") or []):
            if not isinstance(q, str) or q not in all_node_id_set:
                warnings.append("node %r: unknown prereq id %r" % (nid, q))
            elif q == nid:
                warnings.append("node %r: prereq must not reference itself" % nid)

    # Hierarchy check: flat chapter->leaf trees make downward subtree rewrites degenerate to 1 node.
    top_level_nodes = [a["node"] for a in all_nodes if a["depth"] == 1]
    nonleaf_nodes = [a["node"] for a in all_nodes if a["node"].get("children")]
    if len(all_nodes) >= 10 and (len(nonleaf_nodes) < 2 or len(nonleaf_nodes) < len(top_level_nodes) / 3.0):
        warnings.append(
            "知识树过于扁平（%d 个节点中仅 %d 个带子节点）：章下平铺叶节点会让「向下 2 代」子树重写只剩自身；"
            "建议按「章 → 核心主题（一级父节点） → 细分考点（二级子节点）」建 2–3 层（章下），父节点本身也写完整三块"
            % (len(all_nodes), len(nonleaf_nodes)))

    if errors:
        raise BuildError("validation failed:\n  - " + "\n  - ".join(errors))

    # fragment sanity: safety/structural failures -> BuildError (exit 1); pedagogy -> warnings (--strict fails)
    node_ids = set(a["node"]["id"] for a in all_nodes)
    node_title_by_id = {a["node"]["id"]: a["node"]["title"] for a in all_nodes}
    mode_by_file = {a["node"].get("file"): (a["node"].get("mode") or "standard") for a in all_nodes}
    hard_errors = []
    for rel, kind in frag_files:
        try:
            txt = (src / rel).read_text(encoding="utf-8")
        except Exception as e:
            raise BuildError("cannot read %s: %s" % (rel, e))
        for e in fragment_hard_errors(txt, kind):
            hard_errors.append("%s: %s" % (rel, e))
        warnings.extend(fragment_teaching_warnings(txt, kind, rel, mode_by_file.get(rel, "standard"), word_budgets))
        if kind == "docs":
            for m in re.finditer(r'<div\b[^>]*\bclass="(?:[^"]*\s)?fc(?:\s[^"]*)?"[^>]*>', txt, re.I):
                tag = m.group(0)
                mk = re.search(r'\bdata-kp="([^"]+)"', tag)
                if not mk:
                    warnings.append('%s: flashcard without data-kp (no "去教程" jump button; add data-kp="kp-...")' % rel)
                elif mk.group(1) not in node_ids:
                    warnings.append("%s: flashcard data-kp=%r not found in outline.json" % (rel, mk.group(1)))
            for m in re.finditer(r'<div\b[^>]*\bclass="(?:[^"]*\s)?quiz-item(?:\s[^"]*)?"[^>]*>', txt, re.I):
                tag = m.group(0)
                mk = re.search(r'\bdata-kp="([^"]+)"', tag)
                if not mk:
                    warnings.append('%s: doc-page .quiz-item without data-kp (错题「记到疑问本」需要定位知识点，加 data-kp="kp-...")' % rel)
                elif mk.group(1) not in node_ids:
                    warnings.append("%s: doc-page .quiz-item data-kp=%r not found in outline.json" % (rel, mk.group(1)))
    if hard_errors:
        raise BuildError("structural/safety validation failed:\n  - " + "\n  - ".join(hard_errors))

    # score path axis (outline.json root scorePath)
    score_items = []
    raw_path = outline.get("scorePath")
    if raw_path is not None and not isinstance(raw_path, list):
        warnings.append("outline.scorePath must be a list; ignored")
        raw_path = []
    for i, it in enumerate(raw_path or []):
        if not isinstance(it, dict):
            warnings.append("scorePath[%d] must be an object; skipped" % i)
            continue
        kp = it.get("kp")
        if kp not in node_ids:
            warnings.append("scorePath[%d]: kp %r not found in outline nodes; skipped" % (i, kp))
            continue
        if it.get("pts") in (None, ""):
            warnings.append("scorePath[%d] (%s): missing pts; skipped" % (i, kp))
            continue
        score_items.append({"kp": kp, "pts": it.get("pts")})
    if raw_path and not (4 <= len(score_items) <= 8):
        warnings.append("outline.scorePath should have 4-8 valid points, got %d" % len(score_items))
    def _norm_stem(s):
        return re.sub(r"[^0-9a-zA-Z\u3400-\u4dbf\u4e00-\u9fff]+", "", s or "").lower()

    nid_by_file = {a["node"].get("file"): a["node"].get("id") for a in all_nodes}
    used_stems = {}
    for a in all_nodes:
        nrel = a["node"].get("file")
        try:
            ntxt = (src / nrel).read_text(encoding="utf-8")
        except Exception:
            continue
        nroot = parse_fragment_tree(ntxt)
        for pb in _nodes_with_class(nroot, "past-q"):
            for qn_el in [x for x in _iter_nodes(pb) if _has_cls(x, "pq-q")][:1]:
                s = _norm_stem(_plain_text(qn_el))
                if s:
                    used_stems.setdefault(s, a["node"]["id"])
        for qb in _nodes_with_class(nroot, "quiz-item"):
            for qn_el in [x for x in _iter_nodes(qb) if _has_cls(x, "quiz-q")][:1]:
                s = _norm_stem(_plain_text(qn_el, skip_classes=("qn", "badge")))
                if s:
                    used_stems.setdefault(s, a["node"]["id"])

    for rel, kind in frag_files:
        if kind == "docs" and (re.search(r'(?:^|[/\\])mock\.html$', rel) or any(p.get("_kind") == "doc" and p.get("file") == rel and p.get("id") == "mock" for p in pages)):
            mtxt = (src / rel).read_text(encoding="utf-8")
            qns = []
            mroot = parse_fragment_tree(mtxt)
            mock_seen = {}
            for qb in _nodes_with_class(mroot, "quiz-item"):
                qn_el = next((x for x in _iter_nodes(qb) if _has_cls(x, "qn")), None)
                txt_qn = _plain_text(qn_el) if qn_el is not None else ""
                mqn = re.search(r'^\s*(\d+)\s*$', txt_qn)
                qns.append(int(mqn.group(1)) if mqn else None)
                q_text_el = next((x for x in _iter_nodes(qb) if _has_cls(x, "quiz-q")), None)
                st = _norm_stem(_plain_text(q_text_el, skip_classes=("qn", "badge")) if q_text_el is not None else "")
                if st:
                    if st in used_stems:
                        warnings.append("%s: 模拟卷题目与节点 %s 中已用题目重复（模拟卷应整合未用过的真题，不足按重点选课后习题补足）" % (rel, used_stems[st]))
                    if st in mock_seen:
                        warnings.append("%s: 模拟卷内部出现重复题干" % rel)
                    mock_seen[st] = True
            if qns and qns != list(range(1, len(qns) + 1)):
                warnings.append("%s: mock quiz .qn numbers must be consecutive 1..%d, got %r" % (rel, len(qns), qns))
        if kind == "docs" and (any(p.get("_kind") == "doc" and p.get("file") == rel and p.get("id") == "cards" for p in pages) or re.search(r'(?:^|[/\\])cards\.html$', rel)):
            croot = parse_fragment_tree((src / rel).read_text(encoding="utf-8"))
            fcs = _nodes_with_class(croot, "fc")
            if not (12 <= len(fcs) <= 60):
                warnings.append("%s: 速记卡总数应为 12–60 张，当前 %d 张" % (rel, len(fcs)))
            section_title = None
            section_counts = []
            for ch in _el_children(croot):
                if ch.tag == "h2":
                    section_title = _plain_text(ch)
                cnt = len(_nodes_with_class(ch, "fc"))
                if cnt:
                    section_counts.append((section_title or "", cnt))
            for stitle, cnt in section_counts:
                if not (2 <= cnt <= 6):
                    warnings.append("%s: 速记卡分组「%s」为 %d 张，规范为每章 2–6 张" % (rel, stitle, cnt))
        if kind == "docs" and any(p.get("_kind") == "doc" and p.get("file") == rel and p.get("id") == "guide" for p in pages):
            groot = parse_fragment_tree((src / rel).read_text(encoding="utf-8"))
            howtos = _nodes_with_class(groot, "howto")
            has_axis_el = any("data-score-axis" in n.attrs for n in _iter_nodes(groot))
            has_table = any(n.tag == "table" for n in _iter_nodes(groot))
            if len(howtos) != 2 or not has_axis_el or has_table:
                warnings.append("%s: 学习指南页只保留两个 .howto 图示例子 + 抢分路径数轴（不放考试信息表格/其他表格）" % rel)
        if kind == "docs" and (re.search(r'(?:^|[/\\])synthesis\.html$', rel) or any(p.get("_kind") == "doc" and p.get("file") == rel and p.get("id") == "synthesis" for p in pages)):
            sroot = parse_fragment_tree((src / rel).read_text(encoding="utf-8"))
            has_svg = any(n.tag == "svg" for n in _iter_nodes(sroot))
            has_step_tbl = any(n.tag == "table" for n in _iter_nodes(sroot))
            has_quiz = bool(_nodes_with_class(sroot, "quiz-item"))
            if has_quiz:
                warnings.append("%s: 跨章串讲页不放 .quiz-item 自测题（串讲写主链路步骤与大题模板，练习归节点与模拟卷）" % rel)
            if not has_svg or not has_step_tbl:
                warnings.append("%s: 跨章串讲页应同时包含主链路安全内联 SVG 图与分步/模板表格（当前 svg=%s, table=%s）"
                                % (rel, "有" if has_svg else "无", "有" if has_step_tbl else "无"))
    has_axis_host = False
    for rel, kind in frag_files:
        if kind != "docs":
            continue
        try:
            ftxt = (src / rel).read_text(encoding="utf-8")
        except Exception:
            continue
        if "data-score-axis" in ftxt:
            has_axis_host = True
            break
    if score_items and not has_axis_host:
        warnings.append("outline.scorePath has %d points but no guide fragment contains data-score-axis; the axis will not be shown" % len(score_items))
    if has_axis_host and not score_items:
        warnings.append("fragment contains data-score-axis but outline.scorePath is empty; the axis placeholder will show an empty hint")

    # analysis page data (outline root "analysis": {papers: [...], shares: [{kp, pts}]})
    analysis_cfg = {"papers": [], "shares": []}
    raw_analysis = outline.get("analysis")
    if raw_analysis is not None:
        if not isinstance(raw_analysis, dict):
            warnings.append("outline.analysis must be an object; ignored")
        else:
            raw_papers = raw_analysis.get("papers")
            if raw_papers is not None and not isinstance(raw_papers, list):
                warnings.append("outline.analysis.papers must be a list; ignored")
                raw_papers = []
            for i, it in enumerate(raw_papers or []):
                if not isinstance(it, dict):
                    warnings.append("analysis.papers[%d] must be an object; skipped" % i)
                    continue
                name = it.get("name")
                if not isinstance(name, str) or not name.strip():
                    warnings.append("analysis.papers[%d]: missing name; skipped" % i)
                    continue
                rec = {"name": name.strip()}
                for k in ("tag", "note"):
                    if isinstance(it.get(k), str) and it[k].strip():
                        rec[k] = it[k].strip()
                analysis_cfg["papers"].append(rec)
            raw_shares = raw_analysis.get("shares")
            if raw_shares is not None and not isinstance(raw_shares, list):
                warnings.append("outline.analysis.shares must be a list; ignored")
                raw_shares = []
            for i, it in enumerate(raw_shares or []):
                if not isinstance(it, dict):
                    warnings.append("analysis.shares[%d] must be an object; skipped" % i)
                    continue
                kp = it.get("kp")
                if kp not in node_ids:
                    warnings.append("analysis.shares[%d]: kp %r not found in outline nodes; skipped" % (i, kp))
                    continue
                pts = _pts_number(it.get("pts"))
                if pts is None or pts <= 0:
                    warnings.append("analysis.shares[%d] (%s): pts must be a positive number; skipped" % (i, kp))
                    continue
                analysis_cfg["shares"].append({"kp": kp, "pts": pts})
            sum_shares = sum(x["pts"] for x in analysis_cfg["shares"])
            total_pts = _pts_number(raw_analysis.get("totalPts"))
            if analysis_cfg["shares"]:
                if total_pts is None or total_pts <= 0:
                    warnings.append("analysis.totalPts missing or non-positive; pie total falls back to listed shares sum (coverage 100%)")
                    analysis_cfg["totalPts"] = sum_shares
                else:
                    analysis_cfg["totalPts"] = total_pts
                    if total_pts + 1e-6 < sum_shares:
                        warnings.append("analysis.totalPts (%s) is smaller than sum of analysis.shares (%s); check full-paper score total"
                                        % (_fmt_num(total_pts), _fmt_num(sum_shares)))
            else:
                analysis_cfg["totalPts"] = total_pts if (total_pts and total_pts > 0) else 0
    has_papers_host = has_pie_host = False
    for rel, kind in frag_files:
        if kind != "docs":
            continue
        try:
            ftxt = (src / rel).read_text(encoding="utf-8")
        except Exception:
            continue
        if "data-paper-list" in ftxt:
            has_papers_host = True
        if "data-score-pie" in ftxt:
            has_pie_host = True
    if analysis_cfg["papers"] and not has_papers_host:
        warnings.append("outline.analysis.papers has %d entries but no doc fragment contains data-paper-list; papers will not be shown" % len(analysis_cfg["papers"]))
    if has_papers_host and not analysis_cfg["papers"]:
        warnings.append("fragment contains data-paper-list but outline.analysis.papers is empty; the list placeholder will show an empty hint")
    if analysis_cfg["shares"] and not has_pie_host:
        warnings.append("outline.analysis.shares has %d points but no doc fragment contains data-score-pie; the pie will not be shown" % len(analysis_cfg["shares"]))
    if has_pie_host and not analysis_cfg["shares"]:
        warnings.append("fragment contains data-score-pie but outline.analysis.shares is empty; the pie placeholder will show an empty hint")

    # outline.ai (browser-side model rewrite) is deprecated and intentionally NOT embedded,
    # so keys/publishableKeys never leak into shared HTML. Updates run via tutor_bridge.py.
    ai_cfg = None

    # local agent bridge: injected by scripts/tutor_bridge.py; when absent/unreachable the page shows share state
    bridge_cfg = None
    b_url = (bridge_url or "").strip()
    b_tok = (bridge_token or "").strip()
    state_file = Path(src) / ".ect-bridge.json"
    if not no_bridge and not (b_url or b_tok) and state_file.is_file():
        # Preserve local bridge on plain rebuilds so a local tutorial never silently becomes "share state".
        try:
            st = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(st, dict):
                b_url = b_url or str(st.get("url") or "")
                b_tok = b_tok or str(st.get("token") or "")
                bridge_start_cmd = bridge_start_cmd or st.get("startCmd")
                bridge_agent_label = bridge_agent_label or st.get("agentLabel")
        except Exception:
            pass
    if not no_bridge and (b_url or b_tok):
        if not (b_url.startswith(("http://127.0.0.1", "http://localhost")) and b_tok):
            raise BuildError("--bridge-url must be http://127.0.0.1:<port> and --bridge-token must be non-empty")
        bridge_cfg = {"enabled": True, "url": b_url.rstrip("/"), "token": b_tok}
        if bridge_start_cmd:
            bridge_cfg["startCmd"] = bridge_start_cmd
        if bridge_agent_label:
            bridge_cfg["agentLabel"] = bridge_agent_label
        if state_file.is_file():
            try:
                st2 = json.loads(state_file.read_text(encoding="utf-8"))
                if isinstance(st2, dict) and st2.get("loginCmd"):
                    bridge_cfg["loginCmd"] = st2["loginCmd"]
            except Exception:
                pass
    elif no_bridge:
        # Explicit share copy: never expose local paths, ports or tokens; reader sees share-only notice.
        bridge_cfg = {"enabled": False, "shareOnly": True}
    else:
        # Local tutorial built before bridge was ever started: distinguish from a share copy so the
        # reader gets an opt-in explanation modal instead of a misleading "share state" toast.
        import shlex
        import subprocess
        local_out = Path(out).resolve() if out else (src.parent / (safe_filename(course) + "-期末速成教程.html"))
        bridge_script = str(Path(__file__).resolve().parent / "tutor_bridge.py")
        cmd_parts = [sys.executable, bridge_script, "--src", str(src), "--out", str(local_out)]
        start_cmd = subprocess.list2cmdline(cmd_parts) if sys.platform.startswith("win") else shlex.join(cmd_parts)
        bridge_cfg = {"enabled": False, "shareOnly": False, "startCmd": start_cmd}

    # ---------- auto knowledge map page ----------
    auto_map = False
    if all_nodes and not any(p.get("id") == MAP_ID for p in pages):
        map_page = {"id": MAP_ID, "title": MAP_TITLE, "group": "开始", "_kind": "map"}
        pos = len(pages)
        for i, p in enumerate(pages):
            if p.get("_kind") == "chapter":
                pos = i
                break
        pages.insert(pos, map_page)
        auto_map = True
    elif not all_nodes:
        warnings.append("no knowledge-point nodes; knowledge map page will not be generated")

    # ---------- auto dropped list page (sidebar: 冲刺, always generated even when dropped == []) ----------
    auto_dropped = False
    if not any(p.get("id") == DROP_ID for p in pages):
        pos = len(pages)
        for i, p in enumerate(pages):
            g = p.get("group") or ("章节" if p.get("_kind") == "chapter" else "文档")
            if g == "冲刺":
                pos = i + 1
        pages.insert(pos, {"id": DROP_ID, "title": DROP_TITLE, "group": "冲刺", "_kind": "dropped"})
        auto_dropped = True
    elif any(p.get("id") == DROP_ID and p.get("_kind") == "doc" for p in pages):
        warnings.append("a manual page with id %r exists; the manual page wins over the auto dropped-list page" % DROP_ID)

    def group_of(p):
        if p.get("group"):
            return p["group"]
        return "章节" if p.get("_kind") == "chapter" else "文档"

    def read_fragment(rel):
        try:
            return (src / rel).read_text(encoding="utf-8")
        except Exception as e:
            raise BuildError("cannot read fragment %s: %s" % (rel, e))

    info_by_node_id = {id(a["node"]): a for a in all_nodes}

    # per-page short cheer lines (replaces the old long footer); outline page may set "cheer"
    DEFAULT_CHEERS = {
        "guide": "先把能拿的分拿到手，再啃难的；顺着数轴从左往右走就对了。",
        "analysis": "时间只花在会考的地方——考频高的先拿下。",
        "map": "哪块还没掌握一眼看清，点进去补上就是分。",
        "dropped": "敢放弃，才拿得到该拿的分。",
        "cards": "考前最后过一遍，进考场心里就有底。",
        "mock": "像正式考试一样先做一遍，再对答案。",
        "chapter": "这一章的分先拿稳，往后越学越顺。",
        "doc": "按自己的节奏来，拿住能拿的分就够了。",
    }

    def cheer_html(p, kind):
        c = p.get("cheer") if isinstance(p, dict) else ""
        if not isinstance(c, str) or not c.strip():
            c = DEFAULT_CHEERS.get(kind) or DEFAULT_CHEERS.get((p or {}).get("id") or "") or ""
        if not c.strip():
            c = DEFAULT_CHEERS.get("doc", "")
        return '<div class="page-cheer">%s</div>\n' % esc(c.strip())

    # ---------- nav ----------
    def nav_kp_links(children, chapter_id):
        out = []
        def rec(nodes):
            for n in nodes:
                nid = n["id"]
                imp = n.get("importance")
                dot = ('<span class="nav-dot imp-%d"></span>' % imp) if imp is not None else '<span class="nav-dot"></span>'
                info = info_by_node_id[id(n)]
                pad = 14 + 12 * info["depth"]
                out.append(
                    '<a class="kp-link" href="#%s" data-id="%s" data-page="%s" data-kp="%s" data-tracked="1" style="padding-left:%dpx">%s<span class="nav-title">%s</span><span class="qflag" title="有未解决的疑问">?</span><i class="tick">✓</i></a>'
                    % (esc(nid), esc(nid), esc(chapter_id), esc(nid), pad, dot, esc(n["title"]))
                )
                rec(n.get("children") or [])
        rec(children)
        return "\n".join(out)

    groups = []
    for p in pages:
        g = group_of(p)
        if g not in groups:
            groups.append(g)

    nav_parts = []
    for g in groups:
        nav_parts.append('<div class="nav-group">%s</div>' % esc(g))
        for p in pages:
            if group_of(p) != g:
                continue
            kind = p["_kind"]
            if kind in ("doc", "map", "dropped"):
                nav_parts.append(
                    '<a class="plain" href="#%s" data-id="%s"><span class="nav-title">%s</span></a>'
                    % (esc(p["id"]), esc(p["id"]), esc(p["title"]))
                )
            else:
                imp = p.get("importance")
                dot = ('<span class="nav-dot imp-%d"></span>' % imp) if imp is not None else ""
                nav_parts.append("\n".join([
                    '<div class="tree-branch" data-ch="%s">' % esc(p["id"]),
                    '<div class="tree-row">',
                    '<button class="tree-toggle" type="button" data-ch="%s" aria-label="展开或收起本章知识点" aria-expanded="false">▾</button>' % esc(p["id"]),
                    '<a href="#%s" data-id="%s" data-chapter="%s">%s<span class="nav-title">%s</span><i class="tick">✓</i></a>'
                    % (esc(p["id"]), esc(p["id"]), esc(p["id"]), dot, esc(p["title"])),
                    '</div>',
                    '<div class="tree-kids">',
                    nav_kp_links(p.get("children") or [], p["id"]),
                    '</div>',
                    '</div>',
                ]))
    nav_html = "\n".join(nav_parts)

    # ---------- render helpers ----------
    def stars_html(n):
        st = stars_of(n)
        if st is None:
            return ""
        tip = "重要程度 %d/5 星" % st
        if n.get("freq"):
            tip += " · " + n["freq"]
        return ('<span class="stars" role="img" aria-label="重要程度 %d/5 星" title="%s">%s%s</span>'
                % (st, esc(tip), '<span class="star on">★</span>' * st, '<span class="star">★</span>' * (5 - st)))

    def render_node(info):
        n = info["node"]
        nid = n["id"]
        depth = info["depth"]
        level = min(depth + 1, 6)
        tag = "h%d" % level
        title = n["title"]
        payload = info["path"]

        head_bits = []
        st_html = stars_html(n)
        if st_html:
            head_bits.append(st_html)
        if n.get("hard"):
            head_bits.append('<span class="badge hard" title="真题中常作为压轴/最难题出现">拔高</span>')
        mode = n.get("mode") or "standard"
        if mode in MODE_LABEL:
            head_bits.append('<span class="badge mode mode-%s" title="%s">%s</span>' % (mode, esc(MODE_TITLE[mode]), MODE_LABEL[mode]))
        tilt = n.get("tilt")
        if tilt:
            head_bits.append('<span class="badge tilt">%s</span>' % TILT_LABEL[tilt])

        tools = [
            '<span class="kp-mastery" title="掌握度"><span class="kpm-bar"><i></i></span><b class="kpm-val">0%</b></span>',
            '<label class="mastery" title="看完本节 = 40"><input type="checkbox" class="read-cb" data-id="%s"><span class="mastery-ui">看完</span></label>' % esc(nid),
            '<label class="mastery" title="理解了 = 30"><input type="checkbox" class="under-cb" data-id="%s"><span class="mastery-ui">理解了</span></label>' % esc(nid),
            '<button class="ask-btn" type="button" data-kp="%s" data-title="%s" data-path="%s">我有疑问</button>' % (esc(nid), esc(title), esc(payload)),
        ]

        rev = rev_nodes.get(nid)
        banner = ""
        if isinstance(rev, dict) and rev:
            parts = ["已按你的疑问重讲"]
            dim = rev.get("dimension") or ""
            if dim:
                parts.append(esc(dim))
            if rev.get("rev") is not None:
                parts.append("第 %s 版" % esc(rev.get("rev")))
            line = " · ".join(parts)
            up = rev.get("upgradedFrom") or rev.get("upgraded")
            if up:
                line += "（已从「%s」升级）" % esc(up)
            if rev.get("note"):
                line += "：" + esc(rev["note"])
            banner = '<div class="revision">%s<button type="button" class="rev-ok" data-id="%s">我懂了</button></div>' % (line, esc(nid))

        prereq_links = []
        for q in (n.get("prereq") or []):
            if isinstance(q, str) and q in node_title_by_id and q != nid:
                prereq_links.append('<a class="prereq-link" href="#%s">%s</a>' % (esc(q), esc(node_title_by_id[q])))
        prereq_bar = (
            '<div class="kp-prereq"><span class="kp-prereq-label">先修</span>%s</div>\n'
            % "、".join(prereq_links)
        ) if prereq_links else ""

        frag = read_fragment(n["file"])
        kids = n.get("children") or []
        kids_html = "\n".join(render_node(info_by_node_id[id(c)]) for c in kids)

        return (
            '<section class="kp depth-%d" id="%s" data-kp="%s" data-ch="%s" data-title="%s" data-path="%s" data-track="1">\n'
            '<div class="kp-head">\n<%s class="kp-title">%s</%s>\n%s\n<div class="kp-tools">%s</div>\n</div>\n'
            '%s%s\n<div class="kp-body">\n%s\n</div>\n%s</section>'
            % (depth, esc(nid), esc(nid), esc(info["chapter_id"]), esc(title), esc(payload),
               tag, esc(title), tag, "".join(head_bits), "".join(tools), prereq_bar, banner, frag, kids_html)
        )

    map_page_html = (
        '<section class="page" id="%s" data-title="%s">\n'
        '<header class="page-head"><div class="kicker">开始</div><h1>%s</h1></header>\n'
        '<div class="km-layout">\n'
        '  <div class="km-main">\n'
        '    <div class="km-top"><span id="kmStats">加载中…</span><span class="km-top-right"><label class="km-toggle"><input type="checkbox" id="kmHideDone"> 隐藏已掌握</label>'
        '<button type="button" class="help-btn" aria-label="查看地图说明" aria-expanded="false" '
        'data-help="点节点看未掌握清单与先修项，点条目跳教程。&#10;绿 = 已掌握 · 小条 = 掌握度 · 开关可淡出已掌握。&#10;虚线 = 前置依赖（前置 → 本节点），右侧可点先修/后续跳转。">?</button></span></div>\n'
        '    <div class="km-canvas" id="kmCanvas"></div>\n'
        '  </div>\n'
        '  <aside class="km-panel" id="kmPanel"></aside>\n'
        '</div>\n%s</section>'
        % (MAP_ID, MAP_TITLE, MAP_TITLE, cheer_html({}, "map"))
    )

    has_drop_note = any(isinstance(it, dict) and str(it.get("note") or "").strip() for it in dropped)
    drop_rows = []
    for it in dropped:
        if isinstance(it, dict):
            dt = it.get("title") or ""
            dr = it.get("reason") or ""
            de = it.get("evidence") or ""
            dn = it.get("note") or ""
        else:
            dt, dr, de, dn = str(it), "", "", ""
        if has_drop_note:
            drop_rows.append(
                '<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td></tr>'
                % (esc(dt), esc(dr) or "—", esc(de) or "—", esc(dn) or "—")
            )
        else:
            drop_rows.append(
                '<tr><td><b>%s</b></td><td>%s</td><td>%s</td></tr>'
                % (esc(dt), esc(dr) or "—", esc(de) or "—")
            )
    target_labels = {"pass": "及格（60–70）", "mid": "中上（70–85）", "high": "冲高分（85+）"}
    target_label = target_labels.get(target, target)
    node_titles = set()
    for info in all_nodes:
        nt = (info.get("node") or {}).get("title") or ""
        if nt:
            node_titles.add(nt)
    for it in dropped:
        dt_check = (it.get("title") or "") if isinstance(it, dict) else str(it)
        if dt_check and dt_check in node_titles:
            warnings.append("dropped item %r also appears as a knowledge-tree node title; dropped items must not stay in the tree/body" % dt_check)
    if drop_rows:
        drop_lead = "当前目标分：%s。以下考点按目标分先不学或仅作了解，把时间留给抢分路径。" % esc(target_label)
        if has_drop_note:
            drop_lead += "「背景速览」供考前扫一眼背景概念，不计入考频权重与自测。"
        drop_table_rows = "\n".join(drop_rows)
    else:
        drop_lead = "当前目标分：%s。本册按目标分未设强制放弃项（保留全部核心考点），时间紧时优先保证抢分路径。" % esc(target_label)
        drop_table_rows = '<tr><td colspan="%d">无整项放弃：按当前目标分保留全部核心考点；若目标分调整或老师划出范围，回对话告诉我重新裁剪即可。</td></tr>' % (4 if has_drop_note else 3)
    drop_note_th = '<th>背景速览（了解即可）</th>' if has_drop_note else ''
    dropped_page_html = (
        '<section class="page" id="%s" data-title="%s">\n'
        '<header class="page-head"><div class="kicker">冲刺</div><h1>%s</h1></header>\n'
        '<div class="doc-body">\n'
        '<p class="lead">%s</p>\n'
        '<table><thead><tr><th>放弃内容</th><th>为什么放弃</th><th>依据（真题）</th>%s</tr></thead><tbody>\n%s\n</tbody></table>\n'
        '</div>\n%s</section>'
        % (DROP_ID, esc(DROP_TITLE), esc(DROP_TITLE), drop_lead, drop_note_th, drop_table_rows, cheer_html({"id": DROP_ID}, "dropped"))
    )

    # ---------- 章节页尾「下一章」跳转按钮（构建期自动插入，源码无需手写） ----------
    next_of = {}
    for idx, p in enumerate(pages):
        if p.get("_kind") != "chapter":
            continue
        nxt_target = None
        for q in pages[idx + 1:]:
            if q.get("_kind") == "chapter":
                nxt_target = ("下一章", q)
                break
        if nxt_target is None:
            for q in pages[idx + 1:]:
                if q.get("_kind") in ("doc", "map", "dropped"):
                    nxt_target = ("下一站", q)
                    break
        if nxt_target:
            next_of[p["id"]] = nxt_target

    def next_chapter_html(pid):
        item = next_of.get(pid)
        if not item:
            return ""
        label, q = item
        return (
            '<a class="next-chapter" href="#%s">'
            '<span class="nc-text"><span class="nc-label">%s</span>'
            '<span class="nc-title">%s</span></span>'
            '<span class="nc-arrow" aria-hidden="true">→</span></a>\n'
            % (esc(q["id"]), esc(label), esc(q["title"]))
        )

    page_parts = []
    for p in pages:
        kind = p["_kind"]
        pid = p["id"]
        title = p["title"]
        group = group_of(p)
        if kind == "map":
            page_parts.append(map_page_html)
        elif kind == "dropped":
            page_parts.append(dropped_page_html)
        elif kind == "doc":
            frag = read_fragment(p["file"])
            page_parts.append(
                '<section class="page" id="%s" data-title="%s">\n'
                '<header class="page-head"><div class="kicker">%s</div><h1>%s</h1></header>\n'
                '<div class="doc-body">\n%s\n</div>\n%s</section>'
                % (esc(pid), esc(title), esc(group), esc(title), frag, cheer_html(p, "doc"))
            )
        else:
            meta = []
            st_html = stars_html(p)
            if st_html:
                meta.append(st_html)
            tilt = p.get("tilt")
            if tilt:
                meta.append('<span class="badge tilt">%s</span>' % TILT_LABEL[tilt])
            if p.get("hours") not in (None, ""):
                meta.append('<span class="meta-item">约 %s 小时</span>' % esc(p["hours"]))
            prereq = p.get("prereq") or []
            links = []
            for q in prereq:
                if q in chapters:
                    links.append('<a href="#%s">%s</a>' % (esc(q), esc(chapters[q]["title"])))
            if links:
                meta.append('<span class="meta-item">先修：%s</span>' % "、".join(links))
            meta.append('<span class="meta-item ch-prog" data-ch="%s"></span>' % esc(pid))
            kids_html = "\n".join(render_node(info_by_node_id[id(c)]) for c in (p.get("children") or []))
            page_parts.append(
                '<section class="page" id="%s" data-title="%s">\n'
                '<header class="page-head"><div class="kicker">%s</div><h1>%s</h1><div class="meta">%s</div></header>\n'
                '%s\n%s%s</section>'
                % (esc(pid), esc(title), esc(group), esc(title), "".join(meta), kids_html,
                   cheer_html(p, "chapter"), next_chapter_html(pid))
            )
    pages_html = "\n".join(page_parts)

    # ---------- embedded JSON ----------
    def prereq_list(d):
        pr = d.get("prereq")
        return [q for q in pr if isinstance(q, str)] if isinstance(pr, list) else []

    def tree_node(n):
        return {
            "id": n["id"], "title": n["title"], "type": "kp",
            "imp": n.get("importance"),
            "stars": stars_of(n),
            "hard": bool(n.get("hard")),
            "freq": n.get("freq") or "",
            "prereq": prereq_list(n),
            "children": [tree_node(c) for c in (n.get("children") or [])],
        }

    tree_json = [
        {
            "id": p["id"], "title": p["title"], "type": "chapter",
            "imp": p.get("importance"), "stars": stars_of(p), "freq": p.get("freq") or "",
            "prereq": prereq_list(p),
            "children": [tree_node(c) for c in (p.get("children") or [])],
        }
        for p in pages if p["_kind"] == "chapter"
    ]

    state_nodes = {}
    for kp_id, r in rev_nodes.items():
        if isinstance(r, dict) and r.get("rev") is not None:
            state_nodes[kp_id] = {"rev": r.get("rev")}

    def safe_json(obj):
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    state_json = safe_json({"resolved": [str(x) for x in resolved], "nodes": state_nodes, "rewriteDepth": rewrite_depth})
    tree_json_s = safe_json(tree_json)

    # ---------- side note (short declaration under the nav) / template ----------
    built_date = datetime.now().strftime("%Y-%m-%d")
    side_bits = []
    if outline.get("examDate"):
        side_bits.append("考试 %s" % esc(outline["examDate"]))
    side_bits.append("%s 生成" % esc(built_date))
    side_bits.append("%d 个知识点" % len(all_nodes))
    side_note_html = (
        '<div class="side-note">\n'
        '<p>%s</p>\n'
        '<p>依据教材/课件/真题；「补充」为延伸，「材料未提供」为缺项。</p>\n'
        '</div>' % " · ".join(side_bits)
    )

    tpl = TEMPLATE.read_text(encoding="utf-8")
    # Load pinned MathJax from the official jsDelivr CDN with SRI verification
    # instead of bundling minified JavaScript in the skill package.
    mathjax_tag = (
        '<script src="%s" integrity="%s" crossorigin="anonymous"></script>'
        % (MATHJAX_CDN_URL, MATHJAX_CDN_SRI)
    )
    repl = {
        "{{MATHJAX_TAG}}": mathjax_tag,
        "{{THEME_CSS}}": build_theme_css(outline.get("theme")),
        "{{COURSE_ID}}": esc(course),
        "{{SUBJECT_TYPE}}": esc(subject),
        "{{TITLE}}": esc(outline.get("title") or (course + " · 期末速成教程")),
        "{{SUBTITLE}}": esc(outline.get("tagline") or ""),
        "{{KICKER}}": esc(outline.get("kicker") or "期末备考"),
        "{{NAV}}": nav_html,
        "{{PAGES}}": pages_html,
        "{{SIDE_NOTE}}": side_note_html,
        "{{STATE_JSON}}": state_json,
        "{{TREE_JSON}}": tree_json_s,
        "{{PATH_JSON}}": safe_json(score_items),
        "{{AI_JSON}}": safe_json(ai_cfg),
        "{{ANALYSIS_JSON}}": safe_json(analysis_cfg),
        "{{BRIDGE_JSON}}": safe_json(bridge_cfg),
    }
    out_html = tpl
    for k, v in repl.items():
        out_html = out_html.replace(k, v)
    leftover = [k for k in repl if k in out_html]
    if leftover:
        raise BuildError("unresolved template placeholders: " + ", ".join(leftover))

    out_path = Path(out).resolve() if out else (src.parent / (safe_filename(course) + "-期末速成教程.html"))
    if write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_html, encoding="utf-8")

    quiz_count = len(re.findall(r'class="quiz-item"', pages_html))
    fc_count = len(re.findall(r'class="fc"', pages_html))
    depth_hist = {}
    for a in all_nodes:
        depth_hist[a["depth"]] = depth_hist.get(a["depth"], 0) + 1

    return {
        "out": str(out_path),
        "pages": len(pages),
        "chapters": len(chapter_ids),
        "nodes": len(all_nodes),
        "nodes_by_depth": depth_hist,
        "quizzes": quiz_count,
        "flashcards": fc_count,
        "warnings": warnings,
        "size_kb": round((out_path.stat().st_size if write and out_path.exists() else len(out_html.encode("utf-8"))) / 1024.0, 1),
        "subjectType": subject,
        "targetScore": target,
        "rewriteDepth": rewrite_depth,
        "map": auto_map,
        "dropped": len(dropped),
        "dropped_page": auto_dropped,
        "scorePath": len(score_items),
        "analysisPapers": len(analysis_cfg["papers"]),
        "analysisShares": len(analysis_cfg["shares"]),
    }


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Build the interactive exam-cram tutorial HTML.")
    ap.add_argument("--src", required=True, help="source directory containing outline.json")
    ap.add_argument("--out", default=None, help="output HTML path (default: next to src dir)")
    ap.add_argument("--bridge-url", default=None, help="local tutor_bridge.py URL (http://127.0.0.1:<port>)")
    ap.add_argument("--bridge-token", default=None, help="local tutor_bridge.py token")
    ap.add_argument("--bridge-start-cmd", default=None, help="command the reader can run in a terminal to restart the bridge")
    ap.add_argument("--bridge-agent-label", default=None, help="human-readable local agent label")
    ap.add_argument("--no-bridge", action="store_true", help="build a clean share copy without local bridge config (never reads .ect-bridge.json)")
    ap.add_argument("--strict", action="store_true", help="fail with non-zero exit code if any build warning is produced")
    args = ap.parse_args()
    try:
        res = build(args.src, args.out, args.bridge_url, args.bridge_token, args.bridge_start_cmd, args.bridge_agent_label, args.no_bridge)
    except BuildError as e:
        print("BUILD FAILED: " + str(e))
        sys.exit(1)
    print("Built: " + res["out"])
    print("  pages: %d (chapters: %d) | knowledge nodes: %d %s | map page: %s"
          % (res["pages"], res["chapters"], res["nodes"], res["nodes_by_depth"], "yes" if res["map"] else "no"))
    print("  quizzes: %d | flashcards: %d | subjectType: %s | targetScore: %s | rewriteDepth: %s"
          % (res["quizzes"], res["flashcards"], res["subjectType"], res["targetScore"], res["rewriteDepth"]))
    print("  score path: %d points | analysis: %d papers, %d shares | size: %.1f KB"
          % (res.get("scorePath", 0), res.get("analysisPapers", 0), res.get("analysisShares", 0), res["size_kb"]))
    if res["warnings"]:
        print("  warnings (%d):" % len(res["warnings"]))
        for w in res["warnings"]:
            print("   - " + w)
    else:
        print("  no warnings")
    if args.strict and res["warnings"]:
        print("STRICT BUILD FAILED: %d warning(s) treated as errors" % len(res["warnings"]), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
