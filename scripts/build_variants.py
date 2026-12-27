#!/usr/bin/env python3
"""Generate single-app (Sonarr-only / Radarr-only) widget manifests from widget.json.

Keeps widget.json as the single source of truth while producing clean single-app
manifests with:
  - Locked scope ("sonarr" or "radarr") and no redundant appsScope dropdown
  - Zero undeclared data.*/status.*/options.* references (and zero non-optional null.* accesses)
  - Tailored descriptions and LF line endings across all platforms

Usage:
  python scripts/build_variants.py
"""
import copy
import json
from pathlib import Path


def rewrite_template_for_single_app(template: str, app: str) -> str:
    out = template
    if app == "sonarr":
        replacements = (
            ('scope: options.appsScope ?? "both",', 'scope: "sonarr",'),
            ('keep: (options.appsScope ?? "both") === "both" ? 8 : 15,', "keep: 15,"),
            (
                'rRawUrl: typeof options.radarrUrl === "string" ? options.radarrUrl.trim().replace(/\\/+$/, "") : "",',
                'rRawUrl: "",',
            ),
            ("rH: data.radarrHealth,", "rH: [],"),
            ("rQ: data.radarrQueue,", "rQ: null,"),
            ("rHS: status.radarrHealth,", "rHS: null,"),
            ("rQS: status.radarrQueue", "rQS: null"),
        )
    elif app == "radarr":
        replacements = (
            ('scope: options.appsScope ?? "both",', 'scope: "radarr",'),
            ('keep: (options.appsScope ?? "both") === "both" ? 8 : 15,', "keep: 15,"),
            (
                'sRawUrl: typeof options.sonarrUrl === "string" ? options.sonarrUrl.trim().replace(/\\/+$/, "") : "",',
                'sRawUrl: "",',
            ),
            ("sH: data.sonarrHealth,", "sH: [],"),
            ("sQ: data.sonarrQueue,", "sQ: null,"),
            ("sHS: status.sonarrHealth,", "sHS: null,"),
            ("sQS: status.sonarrQueue,", "sQS: null,"),
        )
    else:
        raise ValueError(f"Unsupported variant: {app}")

    for old, new in replacements:
        if old not in out:
            raise RuntimeError(f"Expected template binding not found for {app}: {old}")
        out = out.replace(old, new, 1)
    return out


def build_variant(base: dict, app: str) -> dict:
    manifest = copy.deepcopy(base)
    if app == "sonarr":
        manifest["name"] = "Arr Health Monitor (Sonarr)"
        manifest["description"] = (
            "Read-only Sonarr health and stuck-queue triage. Surfaces /api/v3/health warnings "
            "with Servarr Wiki links and highlights failed, blocked, or waiting-to-import queue "
            "items with human-readable reasons. Reuses your existing Sonarr integration; viewers "
            "need full integration access."
        )
        manifest["sources"] = {
            "default": {
                "type": "integration",
                "name": "Sonarr",
                "integrationKind": "sonarr",
            }
        }
        manifest["requests"] = {
            "sonarrHealth": copy.deepcopy(base["requests"]["sonarrHealth"]),
            "sonarrQueue": copy.deepcopy(base["requests"]["sonarrQueue"]),
        }
        manifest["options"].pop("appsScope", None)
        manifest["options"].pop("radarrUrl", None)
        manifest["options"]["showAppIcons"]["description"] = (
            "Display official Sonarr and download client icons (SABnzbd, NZBGet, qBittorrent, "
            "Transmission, Deluge, ruTorrent) from homarr-labs/dashboard-icons. Turn off "
            "for built-in Tabler icons only (zero external image requests)."
        )
        manifest["options"]["showFooter"]["description"] = (
            "Show queue count summary and direct Sonarr link at the bottom of the widget."
        )
        manifest["template"] = rewrite_template_for_single_app(manifest["template"], "sonarr")
    elif app == "radarr":
        manifest["name"] = "Arr Health Monitor (Radarr)"
        manifest["description"] = (
            "Read-only Radarr health and stuck-queue triage. Surfaces /api/v3/health warnings "
            "with Servarr Wiki links and highlights failed, blocked, or waiting-to-import queue "
            "items with human-readable reasons. Reuses your existing Radarr integration; viewers "
            "need full integration access."
        )
        manifest["sources"] = {
            "default": {
                "type": "integration",
                "name": "Radarr",
                "integrationKind": "radarr",
            }
        }
        r_health = copy.deepcopy(base["requests"]["radarrHealth"])
        r_queue = copy.deepcopy(base["requests"]["radarrQueue"])
        r_health["source"] = "default"
        r_queue["source"] = "default"
        manifest["requests"] = {
            "radarrHealth": r_health,
            "radarrQueue": r_queue,
        }
        manifest["options"].pop("appsScope", None)
        manifest["options"].pop("sonarrUrl", None)
        manifest["options"]["showAppIcons"]["description"] = (
            "Display official Radarr and download client icons (SABnzbd, NZBGet, qBittorrent, "
            "Transmission, Deluge, ruTorrent) from homarr-labs/dashboard-icons. Turn off "
            "for built-in Tabler icons only (zero external image requests)."
        )
        manifest["options"]["showFooter"]["description"] = (
            "Show queue count summary and direct Radarr link at the bottom of the widget."
        )
        manifest["template"] = rewrite_template_for_single_app(manifest["template"], "radarr")
    else:
        raise ValueError(f"Unsupported variant: {app}")
    return manifest


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    base = json.loads((repo_root / "widget.json").read_text(encoding="utf-8"))
    for app in ("sonarr", "radarr"):
        out_dir = repo_root / "variants" / f"{app}-only"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "widget.json"
        variant = build_variant(base, app)
        out_path.write_text(
            json.dumps(variant, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"Wrote {out_path.relative_to(repo_root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
