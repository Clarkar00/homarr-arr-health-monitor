#!/usr/bin/env python3
"""Local zero-dependency mock Sonarr v4 & Radarr v5 HTTP server for isolated testing.

Simulates:
  - Sonarr v4 API on http://127.0.0.1:8989 (override with --sonarr-port)
  - Radarr v5 API on http://127.0.0.1:7878 (override with --radarr-port)

Endpoints served on both:
  - GET /api/v3/system/status (lets Homarr's Integration Test pass!)
  - GET /api/v3/health
  - GET /api/v3/queue

Scenarios (--scenario <name>, or live switch via query ?scenario=<name>):
  - warning         : Health errors/warnings + failed/importBlocked/importPending + active downloads (default)
  - healthy         : Zero health warnings, clean active downloads ("All clear" in problems mode)
  - empty           : Zero health warnings and empty queues
  - partial-outage  : Sonarr healthy/warning, Radarr returns HTTP 502 Bad Gateway
  - auth-error      : Both return HTTP 401 Unauthorized
  - stress-25       : 25 mixed queue items per app (50 total, reporting totalRecords=60 per app) for render budget testing

Usage:
  python tests/mock_arr_server.py --scenario warning
  python tests/mock_arr_server.py --scenario healthy --api-key test-secret-key
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from urllib.parse import parse_qs, urlparse


def make_fixtures(app: str, scenario: str) -> tuple[int, object, object]:
    """Returns (http_status, health_payload, queue_payload)."""
    if scenario == "auth-error":
        return 401, {"error": "Unauthorized"}, {"error": "Unauthorized"}
    if scenario == "partial-outage" and app == "radarr":
        return 502, {"error": "Bad Gateway"}, {"error": "Bad Gateway"}

    if scenario == "empty":
        return 200, [], {"page": 1, "pageSize": 25, "totalRecords": 0, "records": []}

    if scenario == "healthy":
        if app == "sonarr":
            records = [
                {
                    "id": 101,
                    "seriesId": 12,
                    "episodeId": 401,
                    "title": "Severance.S02E05.2160p.ATVP.WEB-DL.DDP5.1.H.265",
                    "size": 4200000000,
                    "sizeleft": 1344000000,
                    "timeleft": "00:04:12",
                    "status": "downloading",
                    "trackedDownloadStatus": "ok",
                    "trackedDownloadState": "downloading",
                    "statusMessages": [{"title": "Severance.S02E05.2160p.ATVP.WEB-DL.DDP5.1.H.265", "messages": []}],
                    "protocol": "usenet",
                    "downloadClient": "SABnzbd",
                    "quality": {"quality": {"name": "WEBDL-2160p"}},
                },
                {
                    "id": 102,
                    "seriesId": 19,
                    "episodeId": 512,
                    "title": "Andor.S02E04.1080p.DSNP.WEB-DL.DDP5.1",
                    "size": 2400000000,
                    "sizeleft": 384000000,
                    "timeleft": "00:01:45",
                    "status": "downloading",
                    "trackedDownloadStatus": "ok",
                    "trackedDownloadState": "downloading",
                    "statusMessages": [],
                    "protocol": "torrent",
                    "downloadClient": "Transmission",
                    "quality": {"quality": {"name": "WEBDL-1080p"}},
                },
            ]
        else:
            records = [
                {
                    "id": 201,
                    "movieId": 88,
                    "title": "Dune.Part.Two.2024.2160p.UHD.BluRay.Remux",
                    "size": 68000000000,
                    "sizeleft": 46920000000,
                    "timeleft": "00:19:05",
                    "status": "downloading",
                    "trackedDownloadStatus": "ok",
                    "trackedDownloadState": "downloading",
                    "statusMessages": [],
                    "protocol": "torrent",
                    "downloadClient": "qBittorrent",
                    "quality": {"quality": {"name": "Remux-2160p"}},
                }
            ]
        return 200, [], {"page": 1, "pageSize": 25, "totalRecords": len(records), "records": records}

    if scenario == "stress-25":
        clients = ["SABnzbd", "qBittorrent", "Transmission", "Deluge", "NZBGet", "ruTorrent", "Aria2", "CustomSeedbox"]
        health = [
            {
                "id": 1,
                "source": "IndexerStatusCheck",
                "type": "warning",
                "message": f"1 indexer temporarily unavailable on {app.title()}",
                "wikiUrl": f"https://wiki.servarr.com/{app}/system#indexers-are-unavailable-due-to-failures",
            },
            {
                "id": 2,
                "source": "UpdateCheck",
                "type": "notice",
                "message": f"New {app.title()} update available",
                "wikiUrl": f"https://wiki.servarr.com/{app}/system",
            },
        ]
        records = []
        for idx in range(25):
            is_err = idx < 3
            is_warn = 3 <= idx < 9
            rec = {
                "id": 1000 + idx,
                "title": f"Sample.Release.{app.title()}.Item.{idx + 1:02d}.1080p.WEB-DL",
                "size": 2000000000,
                "sizeleft": 0 if (is_err or is_warn) else (idx * 70000000),
                "timeleft": "" if (is_err or is_warn) else f"00:{idx:02d}:15",
                "status": "failed" if is_err else "completed" if is_warn else "downloading",
                "trackedDownloadStatus": "error" if is_err else "warning" if is_warn else "ok",
                "trackedDownloadState": "failed" if is_err else "importBlocked" if idx < 6 else "importPending" if is_warn else "downloading",
                "statusMessages": (
                    [{"title": "Release", "messages": [f"Simulated import problem #{idx + 1}"]}]
                    if (is_err or is_warn)
                    else []
                ),
                "protocol": "usenet" if idx % 2 == 0 else "torrent",
                "downloadClient": clients[idx % len(clients)],
                "quality": {"quality": {"name": "WEBDL-1080p"}},
            }
            if app == "sonarr":
                rec["seriesId"] = None if idx == 4 else (idx + 1)
            else:
                rec["movieId"] = None if idx == 4 else (idx + 1)
            records.append(rec)
        return 200, health, {"page": 1, "pageSize": 25, "totalRecords": 60, "records": records}

    # Default "warning" (and Sonarr side of "partial-outage")
    if app == "sonarr":
        health = [
            {
                "id": 1,
                "source": "IndexerStatusCheck",
                "type": "error",
                "message": "All indexers are unavailable due to failures for more than 6 hours",
                "wikiUrl": "https://wiki.servarr.com/sonarr/system#indexers-are-unavailable-due-to-failures",
            },
            {
                "id": 2,
                "source": "UpdateCheck",
                "type": "notice",
                "message": "New Sonarr maintenance update is available",
                "wikiUrl": "https://wiki.servarr.com/sonarr/system",
            },
        ]
        records = [
            {
                "id": 301,
                "seriesId": 19,
                "episodeId": 511,
                "title": "Andor.S02E03.1080p.WEB-DL.DDP5.1.H.264-GROUP",
                "size": 2100000000,
                "sizeleft": 0,
                "status": "failed",
                "trackedDownloadStatus": "error",
                "trackedDownloadState": "failed",
                "errorMessage": "Repair failed, not enough repair blocks",
                "statusMessages": [],
                "protocol": "usenet",
                "downloadClient": "SABnzbd",
                "quality": {"quality": {"name": "WEBDL-1080p"}},
            },
            {
                "id": 302,
                "seriesId": None,
                "episodeId": None,
                "title": "The.Pitt.S01E08.1080p.MAX.WEB-DL",
                "size": 1950000000,
                "sizeleft": 0,
                "status": "completed",
                "trackedDownloadStatus": "warning",
                "trackedDownloadState": "importPending",
                "statusMessages": [
                    {
                        "title": "The.Pitt.S01E08.1080p.MAX.WEB-DL",
                        "messages": ["Found sample video or unmatched episode mapping"],
                    }
                ],
                "protocol": "torrent",
                "downloadClient": "Transmission",
                "quality": {"quality": {"name": "WEBDL-1080p"}},
            },
            {
                "id": 303,
                "seriesId": 33,
                "episodeId": 702,
                "title": "Slow.Horses.S04E02.1080p.WEB-DL",
                "size": 1800000000,
                "sizeleft": 162000000,
                "timeleft": "00:01:10",
                "status": "downloading",
                "trackedDownloadStatus": "ok",
                "trackedDownloadState": "downloading",
                "statusMessages": [],
                "protocol": "usenet",
                "downloadClient": "NZBGet",
                "quality": {"quality": {"name": "WEBDL-1080p"}},
            },
        ]
        return 200, health, {"page": 1, "pageSize": 25, "totalRecords": len(records), "records": records}

    health = [
        {
            "id": 10,
            "source": "DiskSpaceCheck",
            "type": "warning",
            "message": "Free space is low on /movies (4.2 GB remaining)",
            "wikiUrl": "https://wiki.servarr.com/radarr/system#disk-space",
        }
    ]
    records = [
        {
            "id": 401,
            "movieId": 92,
            "title": "Blade.Runner.2049.2017.2160p.WEB-DL.DV",
            "size": 24500000000,
            "sizeleft": 0,
            "status": "completed",
            "trackedDownloadStatus": "warning",
            "trackedDownloadState": "importBlocked",
            "statusMessages": [
                {
                    "title": "Blade.Runner.2049.2017.2160p.WEB-DL.DV",
                    "messages": ["Not a Custom Format upgrade for existing movie file (score 1200 <= 1450)"],
                }
            ],
            "protocol": "torrent",
            "downloadClient": "qBittorrent",
            "quality": {"quality": {"name": "WEBDL-2160p"}},
        },
        {
            "id": 402,
            "movieId": 104,
            "title": "Interstellar.2014.2160p.UHD.BluRay",
            "size": 52000000000,
            "sizeleft": 13520000000,
            "timeleft": "00:06:18",
            "status": "downloading",
            "trackedDownloadStatus": "ok",
            "trackedDownloadState": "downloading",
            "statusMessages": [],
            "protocol": "torrent",
            "downloadClient": "Deluge",
            "quality": {"quality": {"name": "Bluray-2160p"}},
        },
    ]
    return 200, health, {"page": 1, "pageSize": 25, "totalRecords": len(records), "records": records}


def build_handler(app: str, default_scenario: str, required_api_key: str | None):
    class ArrMockHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: object) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            if required_api_key:
                provided = self.headers.get("X-Api-Key") or (qs.get("apikey") or [None])[0]
                if provided != required_api_key:
                    self._send_json(401, {"error": "Unauthorized"})
                    return

            scenario = (qs.get("scenario") or [default_scenario])[0]
            if parsed.path == "/api/v3/system/status":
                code, _, _ = make_fixtures(app, scenario)
                if code != 200:
                    self._send_json(code, {"error": "Mock failure"})
                    return
                self._send_json(
                    200,
                    {
                        "appName": app.title(),
                        "version": "4.0.10.2544" if app == "sonarr" else "5.14.0.9383",
                        "isDebug": False,
                        "isProduction": False,
                    },
                )
                return

            if parsed.path == "/api/v3/health":
                code, health, _ = make_fixtures(app, scenario)
                self._send_json(code, health)
                return

            if parsed.path == "/api/v3/queue":
                code, _, queue = make_fixtures(app, scenario)
                if code == 200 and isinstance(queue, dict) and isinstance(queue.get("records"), list):
                    raw_ps = (qs.get("pageSize") or [None])[0]
                    if raw_ps is not None:
                        try:
                            ps = int(raw_ps)
                        except ValueError:
                            ps = None
                        if ps is not None and ps >= 0:
                            queue = {**queue, "pageSize": ps, "records": queue["records"][:ps]}
                self._send_json(code, queue)
                return

            self._send_json(404, {"error": f"Unknown mock path: {parsed.path}"})

        def log_message(self, fmt: str, *args) -> None:
            print(f"[{app}] {self.address_string()} - {fmt % args}")

    return ArrMockHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Local mock Sonarr & Radarr v3 API server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--sonarr-port", type=int, default=8989, help="Sonarr port (default: 8989)")
    parser.add_argument("--radarr-port", type=int, default=7878, help="Radarr port (default: 7878)")
    parser.add_argument(
        "--scenario",
        default="warning",
        choices=["warning", "healthy", "empty", "partial-outage", "auth-error", "stress-25"],
        help="Default mock scenario (default: warning)",
    )
    parser.add_argument("--api-key", default=None, help="Optional X-Api-Key required by mock endpoints")
    args = parser.parse_args()

    sonarr = ThreadingHTTPServer((args.host, args.sonarr_port), build_handler("sonarr", args.scenario, args.api_key))
    radarr = ThreadingHTTPServer((args.host, args.radarr_port), build_handler("radarr", args.scenario, args.api_key))

    print(f"Mock Sonarr v4 listening on http://{args.host}:{args.sonarr_port} (scenario={args.scenario})")
    print(f"Mock Radarr v5 listening on http://{args.host}:{args.radarr_port} (scenario={args.scenario})")
    print("Press Ctrl+C to stop.")

    t_radarr = threading.Thread(target=radarr.serve_forever, daemon=True)
    t_radarr.start()
    try:
        sonarr.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sonarr.shutdown()
        radarr.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
