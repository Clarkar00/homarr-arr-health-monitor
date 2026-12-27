#!/usr/bin/env python3
"""Render every manifest with Homarr's real renderer and limits.

First run clones Homarr and installs its packages into .homarr-src/ (git-ignored).
Needs git, Node 22+ and bun. Usage: python scripts/render_check.py
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HOMARR_TAG = "v2.17.1"
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / ".homarr-src"
SPEC = ROOT / "tests" / "render" / "arr-health.render.spec.tsx"
DEST = Path("packages/widgets/src/custom-api/arr-health.render.spec.tsx")
SCENARIOS = ("warning", "healthy", "empty", "partial-outage", "auth-error", "stress-25")

sys.path.insert(0, str(ROOT / "tests"))
import mock_arr_server  # noqa: E402


def run(args: list[str], **kwargs) -> int:
    exe = shutil.which(args[0])
    if not exe:
        raise SystemExit(f"{args[0]} is not installed or not on PATH")
    return subprocess.run([exe, *args[1:]], **kwargs).returncode


def main() -> int:
    if not (SRC / "package.json").exists():
        if run(["git", "clone", "--depth", "1", "--branch", HOMARR_TAG,
                "https://github.com/homarr-labs/homarr.git", str(SRC)]):
            return 1
    if not (SRC / "node_modules" / "vitest").exists():
        if run(["bun", "install", "--ignore-scripts"], cwd=SRC):
            return 1
    fixtures = {s: {a: mock_arr_server.make_fixtures(a, s) for a in ("sonarr", "radarr")} for s in SCENARIOS}
    fixture_file = SRC / "arr-fixtures.json"
    fixture_file.write_text(json.dumps(fixtures), encoding="utf-8")
    shutil.copyfile(SPEC, SRC / DEST)
    env = {**os.environ, "ARR_REPO": ROOT.as_posix(), "ARR_FIXTURES": fixture_file.as_posix()}
    return run(["bun", "x", "vitest", "run", DEST.as_posix()], cwd=SRC, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
