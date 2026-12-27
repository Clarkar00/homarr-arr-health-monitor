# Changelog

All notable changes to **Arr Health Monitor** will be documented in this file.

## [1.0.2] — Season Packs

### Fixed
- Season packs show as one row with an episode count. Sonarr lists a pack once per episode, so one stuck 24-episode pack looked like 12 separate issues.
- A season pack no longer fills the whole checked page and hides other stuck downloads. The widget now checks 40 queue records per app instead of 12, and shows problem downloads first.
- Many health alerts at once no longer exceed Homarr's render limits.
- Issue counts show a `+` when part of the queue was not checked, and downloads longer than a day show time left as `3d 04:12:33`.

## [1.0.1] — Pre-Workshop Hardening

### Added
- Real Homarr `v2.17.1` renderer test suite (`scripts/render_check.py` and `tests/render/arr-health.render.spec.tsx`) verifying Workshop schema validation, interpreter limits, partial queues, malformed responses, and warning semantics across all three manifests.

### Fixed
- Stayed safely inside Homarr's template interpreter limits (25,000 operations / 4,000 collection items) under heavy queues and 24-episode season packs by lowering queue `pageSize` from `25` to `12` and capping processed `statusMessages` to 3 entries (2 messages each).
- Prevented false green **All clear** / `OK` states when a queue has more items than the checked page—now shows a blue **No problems found so far** banner (`[data-arr-health="partly-checked"]`) and a `12/40 checked` pill.
- Surfaced HTTP `200` wrong-shape responses (such as reverse-proxy login pages) as explicit `Unexpected response` errors instead of treating them as healthy.
- Reduced false warnings by defaulting **Flag waiting-to-import items** to **Off**, flagging `downloadClientUnavailable` queue items, replacing "active downloads running normally" with "other item(s) in queue", and removing the missing `aria2.svg` icon lookup so Aria2 falls back cleanly to the built-in download icon.

## [1.0.0] — Initial Release

### Added
- Strictly read-only (`GET` only) `homarr-custom-widget-v2` manifest (`widget.json`) for Sonarr & Radarr system health (`/api/v3/health`) and queue triage (`/api/v3/queue`).
- Problems-only mode with a WCAG AA compliant green **All clear** state, plus Full Overview mode showing active downloads with accessible `role="progressbar"` bars.
- Compact (~4×2) and Expanded (~6×4) responsive layouts with native Homarr Light and Dark Mantine 9 tokens and `data-arr-health` / `data-severity` Custom CSS hooks.
- Official `homarr-labs/dashboard-icons` support for Sonarr, Radarr, SABnzbd, NZBGet, qBittorrent, Transmission, Deluge, and ruTorrent, plus a `showAppIcons` switch for built-in Tabler icons only (zero external image requests).
- Independent per-app fault tolerance (partial outage banners when one app is unreachable while the other remains live).
- Single-app variant generator (`scripts/build_variants.py`) producing LF-normalized `variants/sonarr-only/widget.json` and `variants/radarr-only/widget.json` with locked scope and zero unused bindings.
- Hardened static privacy & schema guardrail (`scripts/check_public.py`), 15-test `unittest` suite (`tests/test_check_public.py`), and local mock Sonarr/Radarr API server (`tests/mock_arr_server.py`).

### Fixed (During Live Homarr v2.17.1 & Independent Review Hardening)
- Replaced numeric `<Icon size={...} />` props with `em`-sized icons inside `<Text>` / `<Anchor size="xs">` wrappers so Tabler icons scale crisply on scaled Homarr boards.
- Hardened template parsing against non-string API fields, whitespace-only titles/sources, `null` entries in `statusMessages`, duplicate `id: 0` health alert keys, and non-finite numeric values using Homarr-sandbox-safe bounds checks (replacing disallowed `Number.isFinite`).
- Prevented premature **All clear** flashes while one of two monitored apps is still loading.
- Improved Light/Dark contrast on the **All clear** banner and filled severity badges (`red.8`, `orange.9`, `blue.8`), and tightened base/wiki URL validation.
- Fixed `scripts/check_public.py` to scan tracked docs, IPv6 private ranges, local user paths, mutating components, and callback shadowing while avoiding false positives on words like `disk-space`.
