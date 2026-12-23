# SPDX-FileCopyrightText: 2026 Kiloloop
# SPDX-License-Identifier: Apache-2.0
"""Write the contents of the plugin-only branch into an empty folder.

The Claude plugin directory follows that branch, so it holds the plugin and none
of the library: the manifest, the estimate skill, a README written for the
listing, and the license.

Usage: python3 scripts/build_plugin_branch.py <empty-folder>
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# path on the plugin branch -> path in this repository
FILES = {
    ".claude-plugin/plugin.json": ".claude-plugin/plugin.json",
    "skills/estimate/SKILL.md": "skills/estimate/SKILL.md",
    "README.md": "integrations/claude-plugin/README.md",
    "LICENSE": "LICENSE",
}


def build(out: Path) -> list[Path]:
    """Copy the plugin's files into ``out``, which must be empty or absent."""
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"{out} is not empty")
    written = []
    for target, source in FILES.items():
        path = out / target
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, path)
        written.append(path)
    return written


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: build_plugin_branch.py <empty-folder>", file=sys.stderr)
        return 2
    try:
        written = build(Path(argv[0]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
