#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sync canonical writing rules from references/writing-guide.md to SKILL.md and tutor_bridge.py.

SSOT: references/writing-guide.md is the ONLY hand-edited source.
Targets:
  1. SKILL.md                       between <!-- SSOT:QUICK_RULES:START --> ... END
  2. scripts/tutor_bridge.py        AGENT_PROMPT_RULES between # SSOT:AGENT_RULES:START ... END

Usage:
    python scripts/sync_rules.py           # rewrite targets from master
    python scripts/sync_rules.py --check   # exit 1 if targets are out of sync
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER = ROOT / "references" / "writing-guide.md"
SKILL = ROOT / "SKILL.md"
BRIDGE = ROOT / "scripts" / "tutor_bridge.py"

Q_START = "<!-- SSOT:QUICK_RULES:START -->"
Q_END = "<!-- SSOT:QUICK_RULES:END -->"
A_START = "<!-- SSOT:AGENT_RULES:START -->"
A_END = "<!-- SSOT:AGENT_RULES:END -->"
PY_A_START = "# SSOT:AGENT_RULES:START"
PY_A_END = "# SSOT:AGENT_RULES:END"


def extract(text, start, end):
    i = text.find(start)
    j = text.find(end)
    if i < 0 or j < 0 or j <= i:
        raise RuntimeError("missing or misordered markers: %s ... %s" % (start, end))
    return text[i + len(start):j].strip("\n")


def replace_block(text, start, end, body):
    i = text.find(start)
    j = text.find(end)
    if i < 0 or j < 0 or j <= i:
        raise RuntimeError("missing target markers: %s ... %s" % (start, end))
    return text[:i + len(start)] + "\n" + body.strip("\n") + "\n" + text[j:]


def expected_texts():
    master = MASTER.read_text(encoding="utf-8")
    quick = extract(master, Q_START, Q_END)
    agent = extract(master, A_START, A_END)
    if '"""' in agent:
        raise RuntimeError("AGENT_RULES block must not contain triple double-quotes")

    skill_txt = SKILL.read_text(encoding="utf-8")
    skill_new = replace_block(skill_txt, Q_START, Q_END, quick)

    bridge_txt = BRIDGE.read_text(encoding="utf-8")
    assignment = 'AGENT_PROMPT_RULES = r"""' + agent.strip("\n") + '\n"""'
    bridge_new = replace_block(bridge_txt, PY_A_START, PY_A_END, assignment)
    return [(SKILL, skill_new), (BRIDGE, bridge_new)]


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Sync writing rules from writing-guide.md to SKILL.md and bridge prompt.")
    ap.add_argument("--check", action="store_true", help="do not write; exit 1 if any target is out of sync")
    args = ap.parse_args()
    stale = []
    for path, content in expected_texts():
        old = path.read_text(encoding="utf-8")
        if old != content:
            if args.check:
                stale.append(str(path))
            else:
                path.write_text(content, encoding="utf-8")
                print("Synced: " + str(path))
    if stale:
        print("SSOT sync out of date (run `python scripts/sync_rules.py`): " + ", ".join(stale), file=sys.stderr)
        sys.exit(1)
    if args.check:
        print("SSOT rules in sync (SKILL.md, tutor_bridge.py).")


if __name__ == "__main__":
    main()
