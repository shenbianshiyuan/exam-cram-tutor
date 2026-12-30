#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Inspect the knowledge tree and print the rewrite scope of a node.

Given a knowledge-point id, print the nodes that must be rewritten together:
the node itself (generation 0) plus its descendants down to --depth generations
(default: outline.rewriteDepth, usually 2). Deeper descendants are listed in
"skipped" because from generation 3 on they are treated as already mastered.

Usage:
    python subtree.py --src <src> --kp kp-1-2            # scope of kp-1-2 (JSON)
    python subtree.py --src <src> --kp kp-1-2 --depth 1  # only 1 generation down
    python subtree.py --src <src> --kp kp-1-2 --with-html  # include fragment HTML
    python subtree.py --src <src> --find 时间复杂度        # find node ids by title
    python subtree.py --src <src> --tree                 # print the whole tree

Exit codes: 0 ok, 1 bad input, 2 node not found (candidates are listed).
Only the Python standard library is used; output is UTF-8 JSON.
"""
import argparse
import json
import sys
from pathlib import Path


def die(msg, code=1):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def force_utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def stars_of(n):
    st = n.get("stars")
    if isinstance(st, int) and not isinstance(st, bool) and 1 <= st <= 5:
        return st
    return {3: 5, 2: 4, 1: 2, 0: 1}.get(n.get("importance"))


class NodeInfo(object):
    __slots__ = ("node", "id", "title", "chapter_id", "chapter_title", "level", "gen",
                 "ancestors", "parent_id", "chapter")

    def __init__(self, node, chapter, level, gen, ancestors, parent_id):
        self.node = node
        self.id = str(node.get("id"))
        self.title = str(node.get("title") or "")
        self.chapter = chapter
        self.chapter_id = str(chapter.get("id"))
        self.chapter_title = str(chapter.get("title") or "")
        self.level = level
        self.gen = gen
        self.ancestors = list(ancestors)
        self.parent_id = parent_id

    @property
    def path(self):
        return " › ".join([self.chapter_title] + self.ancestors + [self.title])


def load_src(src):
    src = Path(src).resolve()
    outline_path = src / "outline.json"
    if not outline_path.exists():
        die("outline.json not found in %s" % src)
    try:
        outline = json.loads(outline_path.read_text(encoding="utf-8"))
    except Exception as e:
        die("outline.json is not valid JSON: %s" % e)
    if not isinstance(outline, dict):
        die("outline.json root must be an object")
    return src, outline


def load_revisions(src):
    p = src / "revisions.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    nodes = data.get("nodes") if isinstance(data, dict) else None
    return nodes if isinstance(nodes, dict) else {}


def walk_tree(outline):
    """Return (ordered list of NodeInfo, chapters dict)."""
    order = []
    chapters = {}
    for p in outline.get("pages") or []:
        if not isinstance(p, dict) or p.get("kind") != "chapter":
            continue
        cid = str(p.get("id"))
        chapters[cid] = p
        kids = p.get("children") or []
        if not isinstance(kids, list):
            continue

        def rec(children, level, gen, ancestors, parent_id):
            for n in children:
                if not isinstance(n, dict) or not n.get("id"):
                    continue
                info = NodeInfo(n, p, level, gen, ancestors, parent_id)
                order.append(info)
                sub = n.get("children") or []
                if isinstance(sub, list):
                    rec(sub, level + 1, gen + 1, ancestors + [info.title], info.id)

        rec(kids, 1, 0, [], cid)
    return order, chapters


def frag_html(src, rel):
    if not rel:
        return None
    fp = src / str(rel)
    if not fp.exists():
        return None
    try:
        return fp.read_text(encoding="utf-8").strip()
    except Exception:
        return None


def by_id(order):
    return dict((i.id, i) for i in order)


def cmd_scope(src, outline, kp, depth, with_html):
    order, chapters = walk_tree(outline)
    index = by_id(order)
    rev_nodes = load_revisions(src)
    warnings = []

    target = index.get(kp)
    if target is None:
        cands = []
        if kp in chapters:
            kids = []
            for i in order:
                if i.chapter_id == kp and i.level == 1:
                    kids.append({"id": i.id, "title": i.title})
            print(json.dumps({"error": "%s is a chapter id, not a knowledge-point id" % kp,
                              "children": kids}, ensure_ascii=False, indent=2))
            sys.exit(2)
        low = kp.lower()
        for i in order:
            if low in i.id.lower() or low in i.title.lower():
                cands.append({"id": i.id, "title": i.title, "path": i.path})
        print(json.dumps({"error": "node %r not found in outline.json" % kp,
                          "candidates": cands[:12]}, ensure_ascii=False, indent=2))
        sys.exit(2)

    # collect the scope: the node itself + descendants within `depth` generations
    in_scope = []
    skipped = []
    missing = []

    def entry(info, gen):
        n = info.node
        rev = rev_nodes.get(info.id)
        rec = {
            "id": info.id,
            "title": info.title,
            "file": n.get("file") or "",
            "gen": gen,
            "level": info.level,
            "mode": n.get("mode") or "standard",
            "stars": stars_of(n),
            "hard": bool(n.get("hard")),
            "tilt": n.get("tilt"),
            "rev": rev.get("rev") if isinstance(rev, dict) else None,
        }
        if info.ancestors:
            rec["under"] = list(info.ancestors)
        if with_html:
            html = frag_html(src, n.get("file"))
            if html is None:
                missing.append({"id": info.id, "file": n.get("file") or ""})
            rec["html"] = html or ""
        return rec

    def rec_scope(info, gen):
        in_scope.append(entry(info, gen))
        for child in order:
            if child.parent_id != info.id:
                continue
            child_gen = gen + 1
            if child_gen <= depth:
                rec_scope(child, child_gen)
            else:
                skipped.append({
                    "id": child.id,
                    "title": child.title,
                    "gen": child_gen,
                    "level": child.level,
                    "reason": "beyond rewriteDepth=%d (generation %d+ is treated as already mastered)" % (depth, depth + 1),
                })
                # still report which deeper nodes exist so the caller can skip them consciously
                collect_beyond(child, child_gen)

    def collect_beyond(info, gen):
        for child in order:
            if child.parent_id != info.id:
                continue
            if child.id not in [s["id"] for s in skipped]:
                skipped.append({
                    "id": child.id,
                    "title": child.title,
                    "gen": gen + 1,
                    "level": child.level,
                    "reason": "beyond rewriteDepth=%d (generation %d+ is treated as already mastered)" % (depth, depth + 1),
                })
            collect_beyond(child, gen + 1)

    rec_scope(target, 0)

    if not with_html:
        for e in in_scope:
            if e["file"] and not (src / e["file"]).exists():
                missing.append({"id": e["id"], "file": e["file"]})

    # useful hints for the rewriter
    if target.node.get("mode") == "skim":
        warnings.append("node is 'skim': offline rewrite may upgrade mode to 'standard'/'deep' in outline.json; online bridge upgrades rewritten questioned skim nodes to 'standard' itself")
    if not in_scope[0]["file"]:
        warnings.append("node has no 'file' field in outline.json; cannot map it to a fragment")

    # Related context outside the downward rewrite scope (parent chain, siblings, prereq links).
    # Used by offline/online rewriters to keep cross-node terminology consistent.
    context = []
    context_seen = set([target.id])

    def add_ctx(info, relation):
        if info is None or info.id in context_seen:
            return
        context_seen.add(info.id)
        rec = {
            "id": info.id,
            "title": info.title,
            "file": info.node.get("file") or "",
            "level": info.level,
            "relation": relation,
            "mode": info.node.get("mode") or "standard",
        }
        if with_html:
            rec["html"] = frag_html(src, info.node.get("file")) or ""
        context.append(rec)

    cur = target
    while cur.parent_id and cur.parent_id in index:
        pnode = index[cur.parent_id]
        add_ctx(pnode, "parent")
        cur = pnode
    for info in order:
        if info.id != target.id and info.parent_id == target.parent_id:
            add_ctx(info, "sibling")
    for q in (target.node.get("prereq") or []):
        if isinstance(q, str) and q in index:
            add_ctx(index[q], "prereq")
    for info in order:
        if target.id in (info.node.get("prereq") or []):
            add_ctx(info, "dependent")

    out = {
        "course": str(outline.get("course") or ""),
        "kp": target.id,
        "title": target.title,
        "path": target.path,
        "chapter": target.chapter_id,
        "level": target.level,
        "rewriteDepth": depth,
        "defaultRewriteDepth": outline.get("rewriteDepth", 2),
        "scopeCount": len(in_scope),
        "in_scope": in_scope,
        "skipped": skipped,
        "context": context,
        "missing_files": missing,
        "warnings": warnings,
    }
    return out


def cmd_find(outline, text):
    order, chapters = walk_tree(outline)
    low = text.lower()
    hits = []
    for cid, cpage in chapters.items():
        ctitle = str(cpage.get("title") or "")
        if low in cid.lower() or low in ctitle.lower():
            hits.append({"id": cid, "title": ctitle, "kind": "chapter", "path": ctitle})
    for i in order:
        if low in i.id.lower() or low in i.title.lower():
            hits.append({"id": i.id, "title": i.title, "kind": "node", "path": i.path,
                         "mode": i.node.get("mode") or "standard", "file": i.node.get("file") or ""})
    return {"query": text, "matches": hits}


def print_tree(outline):
    order, chapters = walk_tree(outline)
    lines = ["%s — %d chapters, %d knowledge points"
             % (outline.get("course") or "course", len(chapters), len(order))]
    for p in outline.get("pages") or []:
        if not isinstance(p, dict) or p.get("kind") != "chapter":
            continue
        lines.append("%s  %s  (stars=%s, %s)" % (p.get("id"), p.get("title") or "",
                                                 p.get("stars"), p.get("importance")))
        for i in order:
            if i.chapter_id == str(p.get("id")):
                lines.append("%s%s  %s  [%s%s%s]"
                             % ("  " * i.level, i.id, i.title,
                                i.node.get("mode") or "standard",
                                ", hard" if i.node.get("hard") else "",
                                ", %s" % i.node.get("file") if i.node.get("file") else ""))
    return "\n".join(lines)


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    force_utf8()
    ap = argparse.ArgumentParser(description="Print the rewrite scope of a knowledge point (node + N generations down).")
    ap.add_argument("--src", required=True, help="source directory containing outline.json")
    ap.add_argument("--kp", default=None, help="knowledge-point id, e.g. kp-1-2")
    ap.add_argument("--depth", type=int, default=None, help="generations below the node (default: outline.rewriteDepth or 2)")
    ap.add_argument("--with-html", action="store_true", help="include each fragment's current HTML")
    ap.add_argument("--out", default=None, help="also write the JSON result to this file")
    ap.add_argument("--find", default=None, metavar="TEXT", help="find node ids whose id/title contains TEXT")
    ap.add_argument("--tree", action="store_true", help="print the whole knowledge tree")
    args = ap.parse_args()

    src, outline = load_src(args.src)

    if args.tree:
        print(print_tree(outline))
        return

    if args.find is not None:
        res = cmd_find(outline, args.find)
        text = json.dumps(res, ensure_ascii=False, indent=2)
        print(text)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
        return

    if not args.kp:
        die("--kp is required (or use --find / --tree)")

    depth = args.depth
    if depth is None:
        d = outline.get("rewriteDepth", 2)
        depth = d if isinstance(d, int) and not isinstance(d, bool) and d >= 0 else 2
    if depth < 0 or depth > 4:
        die("--depth must be between 0 and 4")

    res = cmd_scope(src, outline, args.kp, depth, args.with_html)
    text = json.dumps(res, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
