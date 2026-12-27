#!/usr/bin/env python3
"""Unit tests for scripts/check_public.py, scripts/build_variants.py, and mock fixtures."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import build_variants  # noqa: E402
import check_public  # noqa: E402
import mock_arr_server  # noqa: E402


class CheckPublicTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_manifest = json.loads((REPO_ROOT / "widget.json").read_text(encoding="utf-8"))

    def _check_dict(self, payload: dict) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "widget.json"
            p.write_text(json.dumps(payload), encoding="utf-8")
            return check_public.validate_manifest(p, REPO_ROOT)

    def test_primary_manifest_passes(self) -> None:
        self.assertEqual(check_public.validate_manifest(REPO_ROOT / "widget.json", REPO_ROOT), [])

    def test_repo_docs_pass_privacy_scan(self) -> None:
        for path, errs in check_public.validate_docs(REPO_ROOT):
            self.assertEqual(errs, [], f"Privacy check failed for {path}: {errs}")

    def test_generated_variants_pass_and_are_cleanly_rewritten(self) -> None:
        for app, unused_reqs, unused_opt in (
            ("sonarr", ("radarrHealth", "radarrQueue"), "radarrUrl"),
            ("radarr", ("sonarrHealth", "sonarrQueue"), "sonarrUrl"),
        ):
            variant = build_variants.build_variant(self.base_manifest, app)
            self.assertEqual(self._check_dict(variant), [])
            self.assertNotIn("appsScope", variant["options"])
            self.assertNotIn(unused_opt, variant["options"])
            for req_id in unused_reqs:
                self.assertNotIn(req_id, variant["template"])
            self.assertNotIn("null.status", variant["template"])
            self.assertNotIn("null.map", variant["template"])
            self.assertNotIn("null.records", variant["template"])

    def test_committed_variants_match_generator_with_lf_endings(self) -> None:
        for app in ("sonarr", "radarr"):
            expected = json.dumps(build_variants.build_variant(self.base_manifest, app), indent=2, ensure_ascii=False) + "\n"
            raw = (REPO_ROOT / "variants" / f"{app}-only" / "widget.json").read_bytes()
            self.assertNotIn(b"\r\n", raw, f"{app}-only variant must use LF line endings")
            self.assertEqual(raw.decode("utf-8"), expected)

    def test_rejects_mutating_request(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["requests"]["sonarrQueue"]["method"] = "DELETE"
        errs = self._check_dict(bad)
        self.assertTrue(any("read-only" in e for e in errs))

    def test_rejects_mutating_components(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["template"] = '<Box><ActionButton requestId="x" /></Box>'
        errs = self._check_dict(bad)
        self.assertTrue(any("forbidden runtime construct" in e for e in errs))

    def test_rejects_callback_shadowing(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["template"] = "<Box>{[].map((data) => data)}</Box>"
        errs = self._check_dict(bad)
        self.assertTrue(any("forbidden runtime construct" in e for e in errs))

    def test_rejects_integration_id_leak(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["sources"]["default"]["integrationId"] = "secret-local-id"
        errs = self._check_dict(bad)
        self.assertTrue(any("disallowed fields" in e for e in errs))

    def test_rejects_non_empty_url_default(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["options"]["sonarrUrl"]["default"] = "https://sonarr.myhome.example"
        errs = self._check_dict(bad)
        self.assertTrue(any("sonarrUrl" in e for e in errs))

    def test_rejects_private_ipv4_and_ipv6(self) -> None:
        bad4 = copy.deepcopy(self.base_manifest)
        bad4["description"] += " Tested on 192.168.1.50"
        self.assertTrue(any("private IPv4" in e for e in self._check_dict(bad4)))

        bad6 = copy.deepcopy(self.base_manifest)
        bad6["description"] += " Host fd7a:115c:a1e0::1"
        self.assertTrue(any("private IPv6" in e for e in self._check_dict(bad6)))

    def test_rejects_local_hostnames_and_user_paths(self) -> None:
        for sample in ("sonarr.home.lan", "arr.mybox.ts.net", "http://localhost:8989"):
            bad = copy.deepcopy(self.base_manifest)
            bad["description"] += f" {sample}"
            self.assertTrue(any("local or internal hostname" in e for e in self._check_dict(bad)), sample)

        bad_path = copy.deepcopy(self.base_manifest)
        bad_path["description"] += r" Built in C:\Users\alice\Projects"
        self.assertTrue(any("local user filesystem path" in e for e in self._check_dict(bad_path)))

    def test_token_regex_avoids_disk_space_false_positive(self) -> None:
        ok = copy.deepcopy(self.base_manifest)
        ok["description"] += " See wiki.servarr.com/radarr/system#disk-space"
        self.assertEqual(self._check_dict(ok), [])

        bad = copy.deepcopy(self.base_manifest)
        bad["description"] += " ghp_1234567890abcdef1234"
        self.assertTrue(any("token-like" in e for e in self._check_dict(bad)))

    def test_rejects_case_insensitive_javascript_uri(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["template"] = '<Anchor href="JavaScript:alert(1)">x</Anchor>'
        self.assertTrue(any("forbidden runtime construct" in e for e in self._check_dict(bad)))

    def test_external_private_pattern_env_var(self) -> None:
        bad = copy.deepcopy(self.base_manifest)
        bad["description"] += " SecretHomelabName"
        prev = os.environ.get("CHECK_PUBLIC_PRIVATE_PATTERNS")
        try:
            os.environ["CHECK_PUBLIC_PRIVATE_PATTERNS"] = "secrethomelabname"
            errs = self._check_dict(bad)
            self.assertTrue(any("external private pattern" in e for e in errs))
        finally:
            if prev is None:
                os.environ.pop("CHECK_PUBLIC_PRIVATE_PATTERNS", None)
            else:
                os.environ["CHECK_PUBLIC_PRIVATE_PATTERNS"] = prev

    def test_mock_server_fixtures_all_scenarios(self) -> None:
        for scenario in ("warning", "healthy", "empty", "partial-outage", "auth-error", "stress-25"):
            for app in ("sonarr", "radarr"):
                code, health, queue = mock_arr_server.make_fixtures(app, scenario)
                self.assertIsInstance(code, int)
                self.assertIsNotNone(health)
                self.assertIsNotNone(queue)


if __name__ == "__main__":
    unittest.main()
