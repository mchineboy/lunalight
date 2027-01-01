#!/usr/bin/env python3
"""Keep Phase 1 and Phase 2 as they were: compare every file with phases.sha256.

usage: locks.py          check
       locks.py --write  record the files as they are now (only when the owner asks)
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "phases.sha256"
LOCKED = ("phase1-original", "phase2-2026")


def current() -> dict[str, str]:
    # Files that git ignores (build output, downloaded compilers) are not part of the lock.
    names = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", *LOCKED],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.split("\0")
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in sorted(filter(None, names))
        if (ROOT / name).is_file()
    }


def main() -> int:
    files = current()
    if sys.argv[1:] == ["--write"]:
        LIST.write_text("".join(f"{value}  {name}\n" for name, value in files.items()))
        print(f"locks: recorded {len(files)} files")
        return 0
    if sys.argv[1:]:
        print(__doc__, file=sys.stderr)
        return 2
    locked = {}
    for line in LIST.read_text().splitlines():
        value, name = line.split("  ", 1)
        locked[name] = value
    problems = [f"missing: {name}" for name in locked if name not in files]
    problems += [f"added: {name}" for name in files if name not in locked]
    problems += [f"changed: {n}" for n in files if n in locked and files[n] != locked[n]]
    print("\n".join(problems) if problems else f"locks: {len(files)} files of Phases 1 and 2 unchanged")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
