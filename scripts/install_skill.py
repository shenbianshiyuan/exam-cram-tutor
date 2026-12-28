#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install exam-cram-tutor into multiple coding-agent Skill directories (stdlib only).

Examples:
    # See all supported targets and their user/project directories
    python scripts/install_skill.py --list

    # Auto-detect installed/configured agent hosts on this machine and install for them
    python scripts/install_skill.py --targets auto

    # Install for specific agents (user scope, copy mode; identical trees skip cleanly, changed dirs need --force & are backed up)
    python scripts/install_skill.py --targets claude,codex,gemini,kimi --force

    # Install once into the cross-agent shared ~/.agents/skills directory
    python scripts/install_skill.py --targets shared-agents

    # Project scope (e.g. .claude/skills, .agents/skills in a repo) + optional context-file guide
    # --context-file writes AGENTS.md/CLAUDE.md: obtain explicit user consent and run --dry-run preview first
    python scripts/install_skill.py --targets claude,codex --scope project --project-dir . --context-file ./AGENTS.md --dry-run

    # Preview without touching anything
    python scripts/install_skill.py --targets claude --dry-run
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent_profiles as ap_reg  # noqa: E402

DEFAULT_SRC = HERE.parent
IGNORE_PATTERNS = ("__pycache__", "*.pyc", ".ect-bridge.json", ".ect-rewrite", ".git", ".DS_Store")

CTX_START = "<!-- EXAM-CRAM-TUTOR:START -->"
CTX_END = "<!-- EXAM-CRAM-TUTOR:END -->"

# Auto-detect hints: target name -> (PATH binaries, home config subdirectories)
AUTO_HINTS = {
    "workbuddy": (["codebuddy", "cbc"], [".workbuddy"]),
    "claude": (["claude"], [".claude"]),
    "codex": (["codex"], [".codex"]),
    "gemini": (["gemini"], [".gemini"]),
    "kimi": (["kimi"], [".kimi-code"]),
    "opencode": (["opencode"], [".config/opencode"]),
    "cursor": (["cursor-agent"], [".cursor"]),
}


def detect_auto_targets(home=None, environ=None):
    env = environ if environ is not None else os.environ
    home = Path(home).expanduser() if home is not None else Path.home()
    found = []
    for target in ("workbuddy", "claude", "codex", "gemini", "kimi", "opencode", "cursor"):
        bins, dirs = AUTO_HINTS[target]
        hit = any(shutil.which(b) for b in bins)
        if not hit:
            for d in dirs:
                if (home / d).is_dir():
                    hit = True
                    break
        if target == "kimi" and env.get("KIMI_CODE_HOME"):
            if Path(env["KIMI_CODE_HOME"]).expanduser().is_dir():
                hit = True
        if hit:
            found.append(target)
    return found


def context_block_for(skill_md_path):
    p = str(Path(skill_md_path).resolve())
    return (
        CTX_START + "\n"
        "### 期末速成教材 Skill（exam-cram-tutor）\n"
        "当用户要求「做期末速成教程 / 复习讲义 / 按真题划重点 / 按我的疑问重讲或更新教材 / 发回 questions.json 重写」时，"
        "先用文件读取工具完整阅读并严格按以下入口文件执行（其 `references/`、`scripts/`、`assets/` 均相对该文件所在目录）：\n"
        "- `" + p + "`\n"
        + CTX_END
    )


def upsert_context_file(path, skill_md_path, dry_run=False, stamp=None):
    path = Path(path).expanduser()
    block = context_block_for(skill_md_path)
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    if CTX_START in old and CTX_END in old:
        i = old.index(CTX_START)
        j = old.index(CTX_END, i) + len(CTX_END)
        new = old[:i] + block + old[j:]
    elif not old.strip():
        new = block + "\n"
    else:
        new = old.rstrip("\n") + "\n\n" + block + "\n"

    if new == old:
        return {"file": str(path), "status": "unchanged", "backup": ""}
    if dry_run:
        return {"file": str(path), "status": ("would_create" if not path.is_file() else "would_update"), "backup": ""}

    path.parent.mkdir(parents=True, exist_ok=True)
    backup = ""
    if path.is_file():
        stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
        bpath = path.with_name(path.name + ".bak-" + stamp)
        shutil.copy2(str(path), str(bpath))
        backup = str(bpath)
    path.write_text(new, encoding="utf-8")
    return {"file": str(path), "status": ("created" if not old else "updated"), "backup": backup}


def _same_real_path(a, b):
    try:
        return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))
    except Exception:
        return False


def _files_map(root):
    root = Path(root)
    import hashlib
    out = {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in (".git", "__pycache__", ".ect-rewrite") for part in p.parts):
            continue
        if p.name.endswith(".pyc") or p.name == ".ect-bridge.json" or ".bak-" in p.name:
            continue
        rel = p.relative_to(root).as_posix()
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def install_one(dest, src_root, use_link=False, force=False, dry_run=False, stamp=None):
    """Install src_root into dest (the full target dir ending with skill name)."""
    dest = Path(dest)
    src_root = Path(src_root).resolve()

    if use_link and dest.is_symlink() and _same_real_path(os.path.realpath(str(dest)), src_root):
        return {"dest": str(dest), "status": "already_linked", "backup": ""}
    if dest.exists() and not use_link and dest.is_dir() and not dest.is_symlink() and not force:
        if _files_map(src_root) == _files_map(dest):
            return {"dest": str(dest), "status": "already_installed", "backup": ""}

    if dest.exists() or dest.is_symlink():
        if not force:
            return {"dest": str(dest), "status": "skipped_exists", "backup": "",
                    "message": "目标已存在；未加 --force 不覆盖（更新请加 --force，会先自动备份）"}
        if dry_run:
            return {"dest": str(dest), "status": "would_backup_and_replace", "backup": ""}

    if dry_run:
        return {"dest": str(dest), "status": ("would_link" if use_link else "would_copy"), "backup": ""}

    dest.parent.mkdir(parents=True, exist_ok=True)
    stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
    backup = ""
    if dest.exists() or dest.is_symlink():
        # Backup first; for symlinks record their target instead of copying target tree.
        if dest.is_symlink():
            target_note = dest.parent / (dest.name + ".symlink-bak-" + stamp + ".txt")
            target_note.write_text(os.readlink(str(dest)), encoding="utf-8")
            backup = str(target_note)
        else:
            bpath = dest.parent / (dest.name + ".bak-" + stamp)
            shutil.copytree(str(dest), str(bpath), symlinks=True)
            backup = str(bpath)
            if not (bpath / "SKILL.md").is_file():
                raise RuntimeError("backup verification failed before replacing %s" % dest)

    # Write into temp sibling then rename (atomic on same filesystem).
    tmp_dest = dest.parent / (".ect-install-tmp-" + str(int(time.time() * 1000)) + "-" + str(os.getpid()))
    if tmp_dest.exists():
        shutil.rmtree(str(tmp_dest), ignore_errors=True)
    try:
        if use_link:
            try:
                os.symlink(str(src_root), str(tmp_dest), target_is_directory=True)
            except OSError as e:
                # Windows without Developer Mode / symlink privilege: fall back to safe copy and report it.
                shutil.copytree(str(src_root), str(tmp_dest), ignore=shutil.ignore_patterns(*IGNORE_PATTERNS))
                status = "copied_fallback_from_link"
                fallback_note = str(e)
            else:
                status = "linked"
                fallback_note = ""
        else:
            shutil.copytree(str(src_root), str(tmp_dest), ignore=shutil.ignore_patterns(*IGNORE_PATTERNS))
            status = "installed"
            fallback_note = ""

        # Remove old dest only after temp copy/link is ready and backup succeeded.
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(str(dest))
        os.rename(str(tmp_dest), str(dest))
        if fallback_note:
            return {"dest": str(dest), "status": status, "backup": backup, "message": "系统不允许创建符号链接，已改为复制安装：" + fallback_note[:120]}
        return {"dest": str(dest), "status": status, "backup": backup}
    except Exception:
        if tmp_dest.exists() or tmp_dest.is_symlink():
            if tmp_dest.is_symlink() or tmp_dest.is_file():
                try:
                    tmp_dest.unlink()
                except Exception:
                    pass
            else:
                shutil.rmtree(str(tmp_dest), ignore_errors=True)
        raise


def _resolve_dest_bases(targets, scope, project_dir, home, environ):
    tmap = ap_reg.install_targets()
    bases = []
    seen = set()
    for t in targets:
        if t not in tmap:
            raise ValueError("未知安装目标 %r（可选：%s）" % (t, ", ".join(sorted(tmap))))
        if scope == "project":
            base = Path(project_dir).resolve() / tmap[t]["project_skill_dir"]
        else:
            base = ap_reg.resolve_user_skill_base(t, environ=environ, home=home)
        key = os.path.normcase(str(base.resolve())) if hasattr(os.path, "normcase") else str(base)
        if key not in seen:
            seen.add(key)
            bases.append((t, base))
    return bases


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Install exam-cram-tutor into multiple coding-agent skill directories.")
    ap.add_argument("--targets", default="auto",
                    help="auto（自动检测）/ all / shared-agents / 逗号分隔目标（workbuddy,claude,codex,gemini,kimi,opencode,cursor,shared-agents）")
    ap.add_argument("--scope", choices=["user", "project"], default="user", help="user（默认用户级）或 project（项目级）")
    ap.add_argument("--project-dir", default=".", help="project 范围的项目根目录（默认当前目录）")
    ap.add_argument("--target-dir", default=None, help="直接指定一个 skills 根目录（如 D:/my-skills），优先级高于 --targets/--scope")
    ap.add_argument("--from-dir", default=str(DEFAULT_SRC), help="skill 源目录（默认本脚本所在的 skill 根目录）")
    ap.add_argument("--link", action="store_true", help="用符号链接代替复制（失败自动回退复制；Windows 需开发者模式/权限）")
    ap.add_argument("--force", action="store_true", help="目标已存在时先备份再替换（不加 --force 遇到已存在目录一律跳过）")
    ap.add_argument("--context-file", action="append", default=[],
                    help="额外向指定 Markdown 引导文件（AGENTS.md / CLAUDE.md / GEMINI.md 等）写入幂等指引块，可重复传（会修改文件：必须事先征得用户明确同意，并先用 --dry-run 预览）")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不写任何文件")
    ap.add_argument("--list", action="store_true", help="列出全部支持的目标与目录并退出")
    ap.add_argument("--home", default=None, help="覆盖用户主目录（测试或自定义环境用；默认系统 home）")
    args = ap.parse_args()

    if args.list:
        tmap = ap_reg.install_targets()
        rows = []
        for k, v in tmap.items():
            rows.append({"target": k, "label": v["label"], "userDir": v["user_skill_dir"],
                         "projectDir": v["project_skill_dir"], "contextFile": v["context_file"]})
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    src_root = Path(args.from_dir).resolve()
    if not (src_root / "SKILL.md").is_file():
        print("ERROR: --from-dir 下找不到 SKILL.md: %s" % src_root, file=sys.stderr)
        sys.exit(2)
    skill_name = ap_reg.skill_name_from_frontmatter(src_root)
    home = Path(args.home).expanduser() if args.home else None
    stamp = time.strftime("%Y%m%d-%H%M%S")

    notes = []
    if args.target_dir:
        pairs = [("custom-dir", Path(args.target_dir).expanduser().resolve())]
    else:
        raw = (args.targets or "auto").strip().lower()
        tmap = ap_reg.install_targets()
        if raw == "all":
            targets = [t for t in tmap if t != "shared-agents"] + ["shared-agents"]
        elif raw == "auto":
            targets = detect_auto_targets(home=home)
            if not targets:
                targets = ["shared-agents"]
                notes.append("未检测到已知 agent 的目录或 CLI，已回退安装到通用 shared-agents（~/.agents/skills）。")
        else:
            targets = [t.strip().lower() for t in raw.split(",") if t.strip()]
        try:
            bases = _resolve_dest_bases(targets, args.scope, args.project_dir, home, os.environ)
        except ValueError as e:
            print("ERROR: " + str(e), file=sys.stderr)
            sys.exit(2)
        pairs = bases

    results, context_results = [], []
    for t, base in pairs:
        dest = Path(base) / skill_name
        r = install_one(dest, src_root, use_link=args.link, force=args.force, dry_run=args.dry_run, stamp=stamp)
        r["target"] = t
        results.append(r)
    if args.context_file:
        installed = next((r for r in results if r["status"] in ("installed", "already_installed", "linked", "copied_fallback_from_link", "already_linked")), None)
        ref_root = Path(installed["dest"]) if installed else src_root
        for cf in args.context_file:
            context_results.append(upsert_context_file(cf, ref_root / "SKILL.md", dry_run=args.dry_run, stamp=stamp))

    out = {
        "ok": all(r["status"] not in ("skipped_exists",) for r in results),
        "skillName": skill_name,
        "scope": ("custom-dir" if args.target_dir else args.scope),
        "results": results,
        "contextFiles": context_results,
        "notes": notes,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(0 if out["ok"] else 3)


if __name__ == "__main__":
    main()
