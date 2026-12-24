#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compute exam weight W = 0.6*S + 0.4*F with the canonical external-paper rule.

Rule (SSOT: references/exam-analysis.md):
- 本校卷每题权重 1.0；外部/外校/非本校卷每题分值 ×0.6（weight=1.0 的本校卷同理）。
- 分值占比 S(k) = 考点折算后分值 / 全部试卷折算后总分（分子分母同口径折算，所有考点 S 之和为 100%）。
  未归并到知识点的题目分值计入分母（总盘子），因此 outline.analysis.totalPts 同样含这部分分值。
- 频次占比 F(k) = 出现过该考点的试卷套数 / 试卷总套数（外部卷频次不打折）。
- 若所有题都没有正分值，则 W = F。
- 等级：按 W 降序累计份额前 ~35% 为 3 级、累计至 ~75% 为 2 级、其余为 1 级；
  仅 1 套卷时改用 S（或题数份额）排序分档；标记 latest=true 的最近一次试卷中命中的考点等级 +1（封顶 3）。

Input JSON (--input):
{
  "papers": [
    {"name": "2024 期末 A 卷", "tag": "本校", "note": "含答案",
     "questions": [{"id": "1", "score": 5, "kp": "kp-1-2"}, {"id": "2", "score": 10, "kps": ["kp-2-1", "kp-2-2"]}]},
    {"name": "2023 外校卷", "tag": "外部",
     "questions": [{"id": "3", "score": 10, "kp": "kp-2-1"}]},
    {"name": "2024 期末 B 卷", "tag": "本校", "latest": true, "questions": [...]}
  ],
  "textbookOnly": ["kp-9-9"]
}

Usage:
    python scripts/calc_weights.py --input questions.json [--outline src/outline.json] [--report report.json] [--md question-bank.md]
"""
import argparse
import json
import sys
from pathlib import Path


def is_external_paper(p):
    if p.get("external") is True:
        return True
    tag = str(p.get("tag") or "")
    name = str(p.get("name") or "")
    if tag in ("外部", "外校", "非本校"):
        return True
    return ("外部" in tag or "外校" in name or "非本校" in tag) and tag != "本校"


def _q_kps(q):
    kps = q.get("kps")
    if isinstance(kps, list):
        return [str(k) for k in kps if k]
    kp = q.get("kp")
    return [str(kp)] if kp else []


def compute(papers, textbook_only=None):
    n_papers = len(papers)
    weights_paper = [0.6 if is_external_paper(p) else 1.0 for p in papers]
    score_qs = []
    total_raw = 0.0
    total_scaled = 0.0
    for p, pw in zip(papers, weights_paper):
        for q in p.get("questions") or []:
            sc = q.get("score")
            if isinstance(sc, (int, float)) and not isinstance(sc, bool) and sc > 0:
                total_raw += sc
                total_scaled += sc * pw
                score_qs.append((p, pw, q, sc))
    has_scores = total_scaled > 0

    s_num = {}
    f_seen = {}
    cnt_seen = {}
    latest_hits = set()
    for p, pw in zip(papers, weights_paper):
        local_seen = set()
        for q in p.get("questions") or []:
            kps = _q_kps(q)
            if not kps:
                continue
            sc = q.get("score")
            share_sc = (sc * pw / len(kps)) if (has_scores and isinstance(sc, (int, float)) and sc > 0) else 0.0
            for k in kps:
                s_num[k] = s_num.get(k, 0.0) + share_sc
                cnt_seen[k] = cnt_seen.get(k, 0) + 1
                local_seen.add(k)
        for k in local_seen:
            f_seen[k] = f_seen.get(k, 0) + 1
        if p.get("latest"):
            latest_hits.update(local_seen)

    all_kps = set(s_num) | set(f_seen) | set(textbook_only or [])
    rows = {}
    for k in all_kps:
        if k in (textbook_only or []) and f_seen.get(k, 0) == 0:
            rows[k] = {"kp": k, "S": 0.0, "F": 0.0, "W": 0.0, "level": 0, "papers": 0, "scaledPts": 0.0}
            continue
        s = (s_num.get(k, 0.0) / total_scaled) if has_scores else 0.0
        f = (f_seen.get(k, 0) / n_papers) if n_papers else 0.0
        w = f if not has_scores else (0.6 * s + 0.4 * f)
        rows[k] = {"kp": k, "S": s, "F": f, "W": w, "level": 1, "papers": f_seen.get(k, 0), "scaledPts": s_num.get(k, 0.0)}

    appeared = [k for k in rows if rows[k]["level"] != 0]
    # Cumulative-share tiering by ranking metric (S when single paper, else W).
    metric_key = "S" if n_papers <= 1 else "W"
    appeared.sort(key=lambda k: (-rows[k][metric_key], -rows[k]["W"], k))
    total_metric = sum(rows[k][metric_key] for k in appeared) or 1.0
    cum = 0.0
    for idx, k in enumerate(appeared):
        share = rows[k][metric_key] / total_metric
        before = cum
        cum += share
        if before < 0.35 - 1e-9 or (idx == 0):
            lv = 3
        elif before < 0.75 - 1e-9:
            lv = 2
        else:
            lv = 1
        if k in latest_hits:
            lv = min(3, lv + 1)
        rows[k]["level"] = lv

    # Pie shares: only KPs appearing in papers (positive scaledPts or positive count proxy).
    shares = []
    for k in appeared:
        pts = rows[k]["scaledPts"] if has_scores else float(cnt_seen.get(k, 0))
        if pts > 0:
            shares.append({"kp": k, "pts": round(pts, 4)})
    shares.sort(key=lambda x: (-x["pts"], x["kp"]))
    if not has_scores:
        pie_total = float(sum(cnt_seen.values()))
        # Unmapped questions (no kp) should still count in denominator:
        unmapped_cnt = 0
        for p in papers:
            for q in p.get("questions") or []:
                if not _q_kps(q):
                    unmapped_cnt += 1
        pie_total += unmapped_cnt
    else:
        pie_total = total_scaled
    return {
        "hasScores": has_scores,
        "totalPts": round(pie_total, 4),
        "rawTotalPts": round(total_raw, 4),
        "shares": shares,
        "weights": sorted(rows.values(), key=lambda r: (-r["W"], r["kp"])),
    }


def write_md(path, papers, res):
    lines = [
        "# 真题分析与权重表",
        "",
        "> 由 `scripts/calc_weights.py` 统一计算：外部卷分值 ×0.6（S 分子分母同折算），F 按出现套数不变；`W = 0.6S + 0.4F`。"
        + ("" if res["hasScores"] else "本批材料无分值信息，W 仅用 F。"),
        "",
        "| 试卷 | 类型 | 折算系数 | 题数 | 折算后分值 |",
        "|---|---|---:|---:|---:|",
    ]
    for p in papers:
        ext = is_external_paper(p)
        qs = p.get("questions") or []
        sc_sum = sum(float(q["score"]) for q in qs if isinstance(q.get("score"), (int, float)) and not isinstance(q.get("score"), bool) and q["score"] > 0)
        pw = 0.6 if ext else 1.0
        lines.append("| %s | %s | %.1f | %d | %s |" % (p.get("name", ""), "外部" if ext else "本校", pw, len(qs), round(sc_sum * pw, 2)))
    lines += [
        "",
        "全卷折算后可统计总分 `totalPts`：**%s**" % res["totalPts"],
        "",
        "| 知识点 id | S（分值占比） | F（频次占比） | W（综合权重） | 等级 | 出现套数 | 折算分值 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in res["weights"]:
        lines.append("| %s | %.4f | %.4f | %.4f | %d | %d | %s |" % (
            r["kp"], r["S"], r["F"], r["W"], r["level"], r["papers"], round(r["scaledPts"], 4)))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Compute W=0.6S+0.4F with external score discount on S only.")
    ap.add_argument("--input", required=True, help="JSON file containing papers[].questions[]")
    ap.add_argument("--outline", default=None, help="optional outline.json to update analysis.shares/totalPts/papers in place")
    ap.add_argument("--report", default=None, help="optional path to write full JSON report")
    ap.add_argument("--md", default=None, help="optional path to write question-bank weight markdown table")
    args = ap.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    papers = data.get("papers") or []
    if not isinstance(papers, list) or not papers:
        print("ERROR: input.papers must be a non-empty list", file=sys.stderr)
        sys.exit(2)
    res = compute(papers, data.get("textbookOnly") or [])
    if args.outline:
        op = Path(args.outline)
        out = json.loads(op.read_text(encoding="utf-8"))
        ana = out.get("analysis") if isinstance(out.get("analysis"), dict) else {}
        old_notes = {p.get("name"): p.get("note") for p in (ana.get("papers") or []) if isinstance(p, dict)}
        new_papers = []
        for p in papers:
            rec = {"name": p.get("name") or "未命名试卷"}
            tag = p.get("tag") or ("外部" if is_external_paper(p) else "本校")
            rec["tag"] = tag
            note = p.get("note") or old_notes.get(rec["name"])
            if not note and not res["hasScores"]:
                note = "无分值信息，按题数估计权重"
            if note:
                rec["note"] = note
            new_papers.append(rec)
        def _collect_tree_ids(items):
            ids = set()
            for it in items or []:
                if not isinstance(it, dict):
                    continue
                if it.get("file") and str(it.get("file")).startswith("nodes/") and it.get("id"):
                    ids.add(it["id"])
                ids |= _collect_tree_ids(it.get("children"))
            return ids
        tree_ids = _collect_tree_ids(out.get("pages"))
        kept_shares = [s for s in res["shares"] if s["kp"] in tree_ids]
        dropped_shares = [s for s in res["shares"] if s["kp"] not in tree_ids]
        if dropped_shares:
            print("NOTE: %d kp(s) not in outline tree (e.g. dropped/unmapped) kept in totalPts only, excluded from shares: %s"
                  % (len(dropped_shares), ", ".join(s["kp"] for s in dropped_shares[:8])), file=sys.stderr)
        ana["papers"] = new_papers
        ana["shares"] = kept_shares
        ana["totalPts"] = res["totalPts"]
        out["analysis"] = ana
        op.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.md:
        write_md(args.md, papers, res)
    print(json.dumps({"totalPts": res["totalPts"], "shares": len(res["shares"]), "hasScores": res["hasScores"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
