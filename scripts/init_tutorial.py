#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Create a tutorial source skeleton (outline.json + starter fragments + analysis notes).

Usage:
    python init_tutorial.py --dir <src_dir> --course "数据结构" \
        [--tagline "..."] [--exam-date 2027-01-08] \
        [--subject stem|humanities|mixed] [--target pass|mid|high] [--force]

Creates:
    <src_dir>/outline.json            (new schema: kind / subjectType / targetScore / scorePath / analysis / dropped)
    <src_dir>/pages/{guide,analysis,cards}.html
    <src_dir>/nodes/kp-1-1.html       (three-block node placeholder)
    <src_dir>/analysis/               (working notes: materials, subject-type, kp-consolidation,
                                       learner-profile, question-bank, changelog)

Existing files are NOT overwritten unless --force is given.
"""
import argparse
import json
from pathlib import Path

SUBJECT_VALUES = ("stem", "humanities", "mixed")
TARGET_VALUES = ("pass", "mid", "high")


def outline_template(course):
    return {
        "course": course,
        "title": course + " · 期末速成教程",
        "tagline": "",
        "kicker": "期末备考",
        "examDate": "",
        "rewriteDepth": 2,
        "subjectType": "stem",
        "targetScore": "mid",
        "dropped": [],
        "analysis": {"papers": [], "shares": [], "totalPts": 0},
        "scorePath": [],
        "pages": [
            {"id": "guide", "kind": "doc", "group": "开始", "title": "怎么用这本教程",
             "file": "pages/guide.html", "cheer": "按数轴从左往右，把能拿的分先拿到手。"},
            {"id": "analysis", "kind": "doc", "group": "开始", "title": "真题考频分析",
             "file": "pages/analysis.html", "cheer": "先看考频再动手，别把时间花在不考的地方。"},
            {"id": "ch01", "kind": "chapter", "group": "章节",
             "title": "第 1 章 · 章节标题（按知识依赖排序，不一定照抄教材目录）",
             "stars": 3, "importance": 2, "hours": 1.5, "prereq": [], "children": [
                 {"id": "kp-1-1", "title": "1.1 核心主题（一级父节点，可写 prereq）", "stars": 3, "importance": 2,
                  "mode": "standard", "freq": "1/1 卷 · 估计", "file": "nodes/kp-1-1.html", "prereq": [], "children": [
                      {"id": "kp-1-1-1", "title": "1.1.1 细分考点（二级子节点）", "stars": 3, "importance": 2,
                       "mode": "standard", "freq": "1/1 卷 · 估计", "file": "nodes/kp-1-1-1.html", "prereq": []},
                  ]},
             ]},
            {"id": "mock", "kind": "doc", "group": "冲刺", "title": "模拟卷",
             "file": "pages/mock.html", "cheer": "像正式考试一样先做一遍，再对答案。"},
            {"id": "cards", "kind": "doc", "group": "冲刺", "title": "考前速记卡",
             "file": "pages/cards.html", "cheer": "考前最后过一遍，进考场心里就有底。"},
        ],
    }


FRAGMENTS = {
    "pages/guide.html": (
        "<!-- TODO: 按 references/writing-guide.md §三 与 references/html-components.md §14 写：\n"
        "  1) 页面只放两个 .howto：提问重写例子 .howto.howto-flow（前）+ 进度条怎么涨 .howto（后，HTML 抄 html-components.md §14），不放考试信息表或 .lead；\n"
        "  2) 抢分路径：只留下面这行容器，数据写进 outline.json 的 scorePath。 -->\n"
        "<div class=\"sec-head\">\n"
        "  <h2>怎么用</h2>\n"
        "  <button type=\"button\" class=\"help-btn\" aria-label=\"查看使用说明\" aria-expanded=\"false\"\n"
        "    data-help=\"地图 → 点节点看未掌握清单，点条目跳教程。\">?</button>\n"
        "</div>\n"

        "<h2>抢分路径</h2>\n"
        "<div class=\"score-axis\" data-score-axis></div>\n"
    ),
    "pages/analysis.html": (
        "<!-- TODO: 页面只有两块空容器；试卷列表与知识点分值写进 outline.json 根 analysis（papers / shares），模板自动渲染。\n"
        "  见 references/exam-analysis.md §5。 -->\n"
        "<h2>参考的试卷</h2>\n"
        "<div data-paper-list></div>\n\n"
        "<h2>知识点分值占比</h2>\n"
        "<div data-score-pie></div>\n"
    ),
    "pages/mock.html": (
        "<!-- TODO: 模拟卷（冲刺组）：按真题/练习题的题型组卷，理科一般为选择 + 填空 + 综合（计算/证明），\n"
        "  文科一般为选择 + 简答（可含论述/材料分析）。格式与自测题相同：每题一个 .quiz-item，\n"
        "  且必须带 data-kp（指向对应知识点 id），题目整题抽自未在节点用过的真题、不足按重点选课后习题补足；选择题写 ol.q-opts[data-answer]，\n"
        "  非选择题不写选项。题号用 <span class='qn'>1</span> 起连续编号。每题必须带 details.quiz-a 与 span.ans-key 答案块（缺答案块属结构硬错误，普通构建直接失败）。 -->\n"
        "<h2>一、选择题</h2>\n"
        "<div class=\"quiz-item\" data-kp=\"kp-1-1\"><div class=\"quiz-q\"><span class=\"qn\">1</span><span class=\"badge soft\">选择</span> 待写：选择题干</div><details class=\"quiz-a\"><summary>答案与解析</summary><div class=\"answer\"><p><span class=\"ans-key\">答案：待写</span></p></div></details></div>\n\n"
        "<h2>二、填空题</h2>\n"
        "<div class=\"quiz-item\" data-kp=\"kp-1-1\"><div class=\"quiz-q\"><span class=\"qn\">2</span><span class=\"badge soft\">填空</span> 待写：填空题干____。</div><details class=\"quiz-a\"><summary>答案与解析</summary><div class=\"answer\"><p><span class=\"ans-key\">答案：待写</span></p></div></details></div>\n\n"
        "<h2>三、综合题</h2>\n"
        "<div class=\"quiz-item\" data-kp=\"kp-1-1\"><div class=\"quiz-q\"><span class=\"qn\">3</span><span class=\"badge soft\">综合</span> 待写：综合计算 / 证明题干</div><details class=\"quiz-a\"><summary>答案与解析</summary><div class=\"answer\"><p><span class=\"ans-key\">答案：待写</span></p></div></details></div>\n"
    ),
    "pages/cards.html": (
        "<!-- TODO: 按章分组写速记卡：h2 章标题 + div.fc-grid > div.fc[data-kp]（data-kp 必填）；最后加「公式与结论表」。\n"
        "  见 references/writing-guide.md §四。 -->\n"
        "<h2>第 1 章 · 章节标题</h2>\n"
        "<div class=\"fc-grid\">\n"
        "  <div class=\"fc\" data-kp=\"kp-1-1\"><div class=\"fc-q\">待写：问题 / 概念名</div><div class=\"fc-a\">待写：1–3 行答案</div></div>\n"
        "</div>\n"
    ),
    "nodes/kp-1-1.html": (
        "<!-- TODO: 替换为三块正文（references/writing-guide.md §二.2），顺序固定、除此之外什么都不写：\n"
        "  1) 知识点（四段式 + 可选演算块，权威口径见 references/writing-guide.md §一）：有新名词才写 div.terms（零新名词省略）→ p「概念联系：…」→ p「必记：」+ ol.memlist → 定理旁 details.proof；之后、首个 past-q 前可放 SVG/table/formula 演算块；正文下限 skim ≥80 / standard ≥200 / deep ≥300（默认不设上限，图表不计字数）\n"
        "  2) 真题及讲解：1–2 个 div.past-q（div.pq-src → p.pq-q →（选择/判断：ol.q-opts[data-answer=\"C\"]，每个选项一个 li）→ 与自测完全相同的 details.quiz-a）\n"
        "  3) 自测题：1–4 个 div.quiz-item（div.quiz-q →（选择：ol.q-opts）→ details.quiz-a[summary: 答案与解析] > div.answer）\n"
        "  真题与自测答案格式一致：details.quiz-a > summary「答案与解析」+ div.answer 内 <p><span class=\"ans-key\">答案：…</span></p>（独占 p）+ 另起 <p>解析：…</p>（真题可加采分点 p）。缺 ans-key 答案块为结构硬错误。\n"
        "  选择题/判断题必须写 ol.q-opts[data-answer]；非选择题不写选项（模板只给一个「答案解析」按钮）。 -->\n"
        "<p><strong>概念联系</strong>：待写（零新名词时从概念联系开始；有新名词请在上方补 div.terms）。</p>\n"
        "<p><strong>必记</strong>：</p>\n<ol class=\"memlist\"><li><span class=\"mem-tag\">要点</span>待写</li></ol>\n"
    ),
    "nodes/kp-1-1-1.html": (
        "<!-- TODO: 替换为三块正文（references/writing-guide.md §二.2），顺序固定、除此之外什么都不写：\n"
        "  1) 知识点（四段式 + 可选演算块，权威口径见 references/writing-guide.md §一）：有新名词才写 div.terms（零新名词省略）→ p「概念联系：…」→ p「必记：」+ ol.memlist → 定理旁 details.proof；之后、首个 past-q 前可放 SVG/table/formula 演算块；正文下限 skim ≥80 / standard ≥200 / deep ≥300（默认不设上限，图表不计字数）\n"
        "  2) 真题及讲解：1–2 个 div.past-q（div.pq-src → p.pq-q →（选择/判断：ol.q-opts[data-answer=\"C\"]，每个选项一个 li）→ 与自测完全相同的 details.quiz-a）\n"
        "  3) 自测题：1–4 个 div.quiz-item（div.quiz-q →（选择：ol.q-opts）→ details.quiz-a[summary: 答案与解析] > div.answer）\n"
        "  真题与自测答案格式一致：details.quiz-a > summary「答案与解析」+ div.answer 内 <p><span class=\"ans-key\">答案：…</span></p>（独占 p）+ 另起 <p>解析：…</p>（真题可加采分点 p）。缺 ans-key 答案块为结构硬错误。\n"
        "  选择题/判断题必须写 ol.q-opts[data-answer]；非选择题不写选项（模板只给一个「答案解析」按钮）。 -->\n"
        "<p><strong>概念联系</strong>：待写（零新名词时从概念联系开始；有新名词请在上方补 div.terms）。</p>\n"
        "<p><strong>必记</strong>：</p>\n<ol class=\"memlist\"><li><span class=\"mem-tag\">要点</span>待写</li></ol>\n"
    ),
}

NOTES = {
    "materials.md": (
        "# 材料清单与可读性\n\n"
        "| 文件 / 来源 | 类型 | 年份 / 范围 | 可读性 | 含答案 | 备注 |\n|---|---|---|---|---|---|\n\n"
        "## 缺口与结论\n\n- 真题：\n- 置信度：\n"
    ),
    "subject-type.md": (
        "# 学科分类\n\n"
        "- 判据：计算 / 证明 / 算法设计 ≥50% → stem；选择 / 填空 / 名词解释 / 简答 / 论述 ≥60% → humanities；两边都明显或各章不同 → mixed\n"
        "- 结论：\n- 依据（题型分值占比）：\n- 混合型逐章 tilt：\n"
    ),
    "kp-consolidation.md": (
        "# 考点整合\n\n"
        "| 知识点 | 所属章 | 性质（考点 / 先修） | 证据 | 后续处理 |\n|---|---|---|---|---|\n\n"
        "## 先修点处理\n\n- 熟练 → 略过（记在这里与 changelog，不进正文）：\n- 不熟 → 前置衔接融入第一个需要它的节点「概念联系」段（不另开补丁块）：\n"
    ),
    "learner-profile.md": (
        "# 学情档案\n\n"
        "- 目标分：pass / mid / high（原始回答：）\n"
        "- 先修基础自评：\n"
        "- 每天可投入 / 范围补充：\n"
        "- （仅当用户本次明确免问第 4 步时填写）免问默认：standard 为主 + 中上（mid）；第 6 步确认情况：\n\n"
        "## mode 分配规则与建议（第 4 步定规则，第 6 步建树落到各节点 mode）\n\n| 考点 / 基础档位 | 结论 | 建议 mode | 理由 |\n|---|---|---|---|\n\n"
        "## 放弃清单（同步 outline.dropped）\n\n| 内容 | 原因 | 依据 |\n|---|---|---|\n"
    ),
    "question-bank.md": (
        "# 真题拆解表\n\n"
        "| 年份 | 来源 | 题号 | 题型 | 分值 | 知识点 | 难度 | 备注 |\n|---|---|---|---|---|---|---|---|\n\n"
        "## 权重与定级\n\n"
        "由 scripts/calc_weights.py 统一计算：S = 折算后考点分值 / 折算后全卷总分（外部卷分值×0.6，分子分母同折算）；F = 出现卷数 / 总卷数（不打折）；W = 0.6S + 0.4F（无分值只用 F）。\n"
        "按 W 降序累计：前 ~35% → 3 必考；到 ~75% → 2 高频；其余有出现 → 1 常规；仅教材提到 → 0 了解。\n\n"
        "| 知识点 | 累计分 S | 出现卷数 F | W | 等级 | stars | 证据 freq |\n|---|---|---|---|---|---|---|\n"
    ),
    "changelog.md": (
        "# 改动记录\n\n"
        "- 初始化骨架：\n"
    ),
}


import sys
def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Initialize a tutorial source skeleton.")
    ap.add_argument("--dir", required=True, help="source directory to create (e.g. ./数据结构-期末速成/src)")
    ap.add_argument("--course", required=True, help="course name, e.g. 数据结构")
    ap.add_argument("--tagline", default="", help="sidebar subtitle")
    ap.add_argument("--exam-date", default="", help="exam date, e.g. 2027-01-08")
    ap.add_argument("--subject", default="stem", choices=SUBJECT_VALUES, help="subjectType (default: stem)")
    ap.add_argument("--target", default="mid", choices=TARGET_VALUES, help="initial placeholder targetScore only (default: mid); step-4 gate still asks user")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()

    src = Path(args.dir).resolve()
    src.mkdir(parents=True, exist_ok=True)
    (src / "pages").mkdir(exist_ok=True)
    (src / "nodes").mkdir(exist_ok=True)
    (src / "analysis").mkdir(exist_ok=True)

    outline = outline_template(args.course)
    outline["subjectType"] = args.subject
    outline["targetScore"] = args.target
    if args.tagline:
        outline["tagline"] = args.tagline
    if args.exam_date:
        outline["examDate"] = args.exam_date

    targets = {"outline.json": json.dumps(outline, ensure_ascii=False, indent=2) + "\n"}
    targets.update(FRAGMENTS)
    for name, content in NOTES.items():
        targets["analysis/" + name] = content

    for rel, content in targets.items():
        path = src / rel
        if path.exists() and not args.force:
            print("skip (exists): %s" % rel)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print("created: %s" % rel)

    print("Done. Next: fill analysis notes -> rewrite outline.json -> write fragments -> run build_tutorial.py")


if __name__ == "__main__":
    main()
