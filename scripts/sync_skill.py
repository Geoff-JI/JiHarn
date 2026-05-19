#!/usr/bin/env python3
"""Sync a downloaded skill package into JiHarn's workspace/skills.

Usage:
  python scripts/sync_skill.py --src "/path/to/downloaded/skill-dir" [--dest workspace/skills/external] [--bump]

The script:
 - Parses SKILL.md frontmatter to determine the skill name (or folder name)
 - Copies the entire directory into the destination under a folder named by the skill id
 - Optionally bumps the patch version in the SKILL.md frontmatter
 - Prints a short verification summary
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
from pathlib import Path
import yaml


FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def read_frontmatter(md_path: Path) -> dict | None:
    try:
        txt = md_path.read_text(encoding="utf-8")
    except OSError:
        return None
    m = FRONT_RE.match(txt)
    if not m:
        return None
    try:
        data = yaml.safe_load(m.group(1)) or {}
        return data
    except Exception:
        return None


def bump_patch_version(ver: str) -> str:
    # Simple semver bump: x.y.z -> x.y.(z+1). If non-semver, append .1
    parts = ver.split(".") if ver else []
    try:
        if len(parts) >= 3:
            parts[-1] = str(int(parts[-1]) + 1)
        elif len(parts) == 2:
            parts.append("1")
        elif len(parts) == 1 and parts[0].isdigit():
            parts = [parts[0], "0", "1"]
        else:
            return ver + ".1"
        return ".".join(parts)
    except Exception:
        return ver + ".1"


def write_bumped_frontmatter(md_path: Path, new_meta: dict) -> None:
    txt = md_path.read_text(encoding="utf-8")
    m = FRONT_RE.match(txt)
    if not m:
        return
    body = txt[m.end():]
    new_yaml = yaml.safe_dump(new_meta, allow_unicode=True)
    new_txt = f"---\n{new_yaml}---\n{body}"
    md_path.write_text(new_txt, encoding="utf-8")


def sync_skill(src: Path, dest_root: Path, bump: bool = False) -> Path:
    if not src.exists():
        raise FileNotFoundError(src)
    # expect SKILL.md in root
    skill_md = src / "SKILL.md"
    if not skill_md.exists():
        raise FileNotFoundError(f"SKILL.md not found in {src}")
    meta = read_frontmatter(skill_md)
    skill_id = None
    if meta:
        skill_id = str(meta.get("name") or meta.get("id") or src.name)
    else:
        skill_id = src.name

    # safe slug
    skill_id = skill_id.replace(" ", "-").lower()

    dest_dir = dest_root / skill_id
    if dest_dir.exists():
        # create a versioned backup
        bak = dest_root / f"{skill_id}.bak"
        if bak.exists():
            shutil.rmtree(bak)
        shutil.move(str(dest_dir), str(bak))

    shutil.copytree(src, dest_dir)

    if bump and meta and "version" in meta:
        old = str(meta.get("version"))
        newv = bump_patch_version(old)
        meta["version"] = newv
        write_bumped_frontmatter(dest_dir / "SKILL.md", meta)

    return dest_dir


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--src", required=True)
    p.add_argument("--dest", default="workspace/skills/external")
    p.add_argument("--bump", action="store_true")
    args = p.parse_args()

    src = Path(args.src).expanduser().resolve()
    dest = Path(args.dest).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)

    try:
        out = sync_skill(src, dest, bump=args.bump)
    except Exception as exc:
        print("ERROR:", exc)
        raise SystemExit(1)

    print("Synced skill to:", out)
    print("Run JiHarn loader or restart the app to pick up the new skill.")


if __name__ == "__main__":
    main()
