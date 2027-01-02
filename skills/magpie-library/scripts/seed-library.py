#!/usr/bin/env python3
"""Seed THIS machine's Magpie Library with skills, then let magpie distribute them
to the local agents (hermes/claude/codex/opencode).

Every machine keeps its own library; this machine's git clones are the content
source. Nothing is pushed anywhere and no other machine is touched.

usage: seed_library.py <listfile> [<listfile> ...]
listfile lines: "<skill-name>" or "<skill-name>|<explicit-source-dir>"
"""
import json
import os
import shutil
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CFG = os.path.join(HOME, ".config", "magpie")
LIB = os.path.join(CFG, "library")
LIBJSON = os.path.join(CFG, "library.json")
LIB_SKILLS = os.path.join(LIB, "skills")
AGENTS = ["hermes", "claude", "codex", "opencode"]

# Candidate content sources on this machine (git clones + Magpie's drop dir).
ROOTS = [
    os.path.join(HOME, "Public/Projects/awesome-fantasy-skills/skills"),
    os.path.join(HOME, "Public/Projects/skills-1datatech"),
    os.path.join(HOME, "projects/awesome-fantasy-skills/skills"),
    os.path.join(HOME, "projects/skills"),
    os.path.join(HOME, "skill-repos/awesome-fantasy-skills/skills"),
    os.path.join(HOME, "skill-repos/skills"),
    os.path.join(HOME, "projects/reese/projects/awesome-fantasy-hermes-skills/skills"),
    os.path.join(HOME, "projects/reese/projects/skills"),
    "/data/workspace/reese/projects/awesome-fantasy-hermes-skills/skills",
    "/data/workspace/reese/projects/skills",
    os.path.join(HOME, ".agents/skills"),
]


def find_source(name):
    for root in ROOTS:
        path = os.path.join(root, name)
        if os.path.isdir(path) and os.path.isfile(os.path.join(path, "SKILL.md")):
            return path
    return None


def magpie():
    return shutil.which("magpie") or os.path.join(HOME, ".local/bin/magpie")


def main():
    names, seen = [], set()
    for f in sys.argv[1:]:
        for line in open(f):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name = line.split("|")[0]
            if name not in seen:
                seen.add(name)
                names.append(name)
    if not names:
        print("no skill names given")
        return 1

    os.makedirs(LIB_SKILLS, exist_ok=True)
    data = {}
    if os.path.exists(LIBJSON):
        shutil.copy2(LIBJSON, LIBJSON + ".bak." + time.strftime("%Y%m%d-%H%M%S"))
        data = json.load(open(LIBJSON))
    else:
        data = {
            "instructions": {"agents": [], "sets": [{"id": "default", "name": "", "on": True}], "each": True},
            "mcp": [],
            "skills": [],
            "applied": {},
        }

    entries = [e for e in (data.get("skills") or []) if isinstance(e, dict)]
    byname = {e.get("name"): e for e in entries}

    added, missing = [], []
    for name in names:
        src = find_source(name)
        if not src:
            missing.append(name)
            continue
        dst = os.path.join(LIB_SKILLS, name)
        if not os.path.isdir(dst):
            shutil.copytree(src, dst)
            added.append(name)
        entry = byname.get(name) or {"name": name, "agents": []}
        for a in AGENTS:
            if a not in entry["agents"]:
                entry["agents"].append(a)
        byname[name] = entry

    ordered = [byname[n] for n in names if n in byname]
    rest = [e for e in entries if e.get("name") not in byname]
    data["skills"] = ordered + rest
    tmp = LIBJSON + ".tmp"
    json.dump(data, open(tmp, "w"), ensure_ascii=False, indent=2)
    os.replace(tmp, LIBJSON)
    print("library skills now:", len(data["skills"]))
    print("copied into library:", added)
    if missing:
        print("NOT on this machine (skipped):", missing)

    mg = magpie()
    conflicts = []
    for name in names:
        if name not in byname:
            continue
        r = subprocess.run([mg, "library", "skill", "agents", name, ",".join(AGENTS)],
                           capture_output=True, text=True)
        out = (r.stdout + r.stderr)
        if "already has a skill of its own" in out:
            conflicts.append(name)

    # keep-own clears the whole agent list on some versions, so resolve conflicts
    # first and then re-assert the ticks for the agents that should still get it.
    for name in conflicts:
        subprocess.run([mg, "library", "skill", "keep-own", name, "hermes"],
                       capture_output=True, text=True)
        print("conflict kept agent's own:", name)
    for name in conflicts:
        subprocess.run([mg, "library", "skill", "agents", name, ",".join(AGENTS)],
                       capture_output=True, text=True)

    r = subprocess.run([mg, "library", "sync"], capture_output=True, text=True)
    print("sync rc:", r.returncode)
    print((r.stdout + r.stderr).strip()[-400:])
    print("--- verify with: magpie library")
    return 0


if __name__ == "__main__":
    sys.exit(main())
