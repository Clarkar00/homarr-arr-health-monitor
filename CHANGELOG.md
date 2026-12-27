# Changelog

All notable changes to **Arr Health Monitor** will be documented in this file.

## [1.0.0] — Initial Release

### Added
- Strictly read-only (`GET` only) `homarr-custom-widget-v2` manifest (`widget.json`) for Sonarr & Radarr system health (`/api/v3/health`) and queue triage (`/api/v3/queue`).
- Problems-only mode with a WCAG AA compliant green **All clear** state, plus Full Overview mode showing active downloads with accessible `role="progressbar"` bars.
- Compact (~4×2) and Expanded (~6×4) responsive layouts with native Homarr Light and Dark Mantine 9 tokens and `data-arr-health` / `data-severity` Custom CSS hooks.
- Official `homarr-labs/dashboard-icons` support for Sonarr, Radarr, SABnzbd, NZBGet, qBittorrent, Transmission, Deluge, ruTorrent, and Aria2, plus a `showAppIcons` switch for built-in Tabler icons only (zero external image requests).
- Independent per-app fault tolerance (partial outage banners when one app is unreachable while the other remains live).
- Single-app variant generator (`scripts/build_variants.py`) producing LF-normalized `variants/sonarr-only/widget.json` and `variants/radarr-only/widget.json` with locked scope and zero unused bindings.
- Hardened static privacy & schema guardrail (`scripts/check_public.py`), 15-test `unittest` suite (`tests/test_check_public.py`), and local mock Sonarr/Radarr API server (`tests/mock_arr_server.py`).

### Fixed (During Live Homarr v2.17.1 & Independent Review Hardening)
- Replaced numeric `<Icon size={...} />` props with `em`-sized icons inside `<Text>` / `<Anchor size="xs">` wrappers so Tabler icons scale crisply on scaled Homarr boards.
- Hardened template parsing against non-string API fields, whitespace-only titles/sources, `null` entries in `statusMessages`, duplicate `id: 0` health alert keys, and non-finite numeric values using Homarr-sandbox-safe bounds checks (replacing disallowed `Number.isFinite`).
- Prevented premature **All clear** flashes while one of two monitored apps is still loading.
- Improved Light/Dark contrast on the **All clear** banner and filled severity badges (`red.8`, `orange.9`, `blue.8`), and tightened base/wiki URL validation.
- Fixed `scripts/check_public.py` to scan tracked docs, IPv6 private ranges, local user paths, mutating components, and callback shadowing while avoiding false positives on words like `disk-space`.
