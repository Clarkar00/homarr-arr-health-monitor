#!/usr/bin/env python3
"""Run all local prototype checks in one command:
  1. Generate single-app variants from widget.json
  2. Run check_public.py on widget.json and generated variants
  3. Run unit tests (tests/test_check_public.py)
  4. Verify mock_arr_server.py fixtures for all scenarios
  5. Print manifest size / budget telemetry
"""
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import build_variants  # noqa: E402
import check_public  # noqa: E402
import mock_arr_server  # noqa: E402


def main() -> int:
    print("=== 1. Building single-app variants ===")
    rc = build_variants.main()
    if rc != 0:
        return rc

    print("\n=== 2. Running public manifest checks ===")
    rc = check_public.main([])
    if rc != 0:
        return rc

    print("\n=== 3. Checking template & manifest budgets ===")
    for p in [REPO_ROOT / "widget.json", *sorted((REPO_ROOT / "variants").glob("*/widget.json"))]:
        data = json.loads(p.read_text(encoding="utf-8"))
        tpl_len = len(data["template"])
        req_count = len(data["requests"])
        opt_count = len(data["options"])
        src_count = len(data["sources"])
        print(
            f"  {p.relative_to(REPO_ROOT)}: template={tpl_len:,}/50,000 chars "
            f"({tpl_len * 100 / 50000:.1f}%), sources={src_count}/8, "
            f"requests={req_count}/64, options={opt_count}/64"
        )

    print("\n=== 4. Verifying mock server fixtures ===")
    for scenario in ("warning", "healthy", "empty", "partial-outage", "auth-error", "stress-25"):
        for app in ("sonarr", "radarr"):
            code, health, queue = mock_arr_server.make_fixtures(app, scenario)
            assert isinstance(code, int)
            assert health is not None and queue is not None
    print("  PASS: All 6 scenarios x 2 apps generated valid JSON fixtures.")

    print("\n=== 5. Running unit tests ===")
    suite = unittest.defaultTestLoader.discover(str(REPO_ROOT / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
