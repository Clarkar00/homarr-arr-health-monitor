# Arr Health Monitor (Sonarr & Radarr)

A strictly read-only health and stuck-queue triage widget for **Homarr v2 Custom Widgets** (`homarr-custom-widget-v2`).

**[Install from Homarr Workshop](https://homarr.dev/workshop/70cavfbeuk8w2gd)** · [Download the manifest](widget.json)

Surfaces Sonarr and Radarr system health alerts alongside failed, blocked, or waiting-to-import queue items with human-readable reasons, automatic app & download client icons, native Homarr Light/Dark theme support, and a calm green **All clear** state when nothing needs attention.

> Tested on Homarr `v2.17.1` · Strictly read-only (`GET` only) · MIT licensed.

## Screenshots

### Dark theme — Health alerts & stuck queue (Expanded)

![Arr Health Monitor in Homarr dark theme showing Sonarr and Radarr health alerts, failed queue item with SABnzbd client chip, and Servarr Wiki links](screenshots/01-warning-dark.png)

### Light theme — Health alerts & stuck queue (Expanded)

![Arr Health Monitor in Homarr light theme showing the same health alerts and stuck queue item](screenshots/02-warning-light.png)

### Compact layout — Dense triage with download client icons

![Arr Health Monitor compact layout showing single-line health alerts and queue items with Sonarr, Radarr, SABnzbd, qBittorrent, and Transmission icons](screenshots/03-compact-dark.png)

### Minimal icons mode — Built-in Tabler icons only (zero external requests)

![Arr Health Monitor with Show brand app and client icons turned off, rendering built-in Homarr Tabler icons for Sonarr, Radarr, and SABnzbd with zero external image requests](screenshots/06-minimal-icons-dark.png)

### Healthy "All clear" state (Dark & Light themes)

![Arr Health Monitor All clear healthy state in Homarr dark theme](screenshots/04-all-clear-dark.png)

![Arr Health Monitor All clear healthy state in Homarr light theme](screenshots/05-all-clear-light.png)

*Illustrative sample data rendered in Homarr v2.17.1, not a live media library. PNG metadata has been stripped.*

## What it shows

- **System Health (`/api/v3/health`):** Errors, warnings, and optional notices from Sonarr and Radarr with direct **Servarr Wiki** troubleshooting links and optional links to `/system/status`.
- **Queue Attention Needed (`/api/v3/queue`):** Failed downloads, `importBlocked` items, optional `importPending` items, and any queue entry carrying `statusMessages` or `errorMessage`—with exact human-readable reasons shown inline in **Expanded** layout and on hover in **Compact** layout.
- **Clean "All clear" state:** Once all monitored apps finish loading and the entire queue has been checked with zero health alerts and zero stuck/failed items, the tile renders a quiet green banner (noting how many other items are in the queue). If a queue has more items than the checked page, it honestly shows a blue **No problems found so far** notice and a `40/60 checked` pill instead of claiming All clear.
- **Problems only vs. Full overview:** Focus strictly on issues by default, or switch to **Full overview** to also list active healthy downloads with accessible progress bars and remaining time.
- **Brand or minimal icons:** Automatically renders official Sonarr, Radarr, SABnzbd, NZBGet, qBittorrent, Transmission, Deluge, and ruTorrent icons from [homarr-labs/dashboard-icons](https://github.com/homarr-labs/dashboard-icons), or toggle **Show brand app & client icons** off for Homarr's built-in Tabler icons only (zero external image requests).
- **Partial outage resilience:** If one server is restarting or unreachable, its status pill turns red with an inline error notice while the other app continues reporting normally.
- **Strictly read-only (`GET` only):** Declares zero mutations—Homarr will not display a *"This widget can change remote data"* warning on import.

## Requirements

- **Homarr 2.x** with Custom Widgets support (tested on Homarr `v2.17.1`).
- Existing **Sonarr** and **Radarr** integrations configured under **Management → Integrations** (no API keys to paste into the widget).
  - Running only Sonarr or only Radarr? Use the dedicated [Single-app variants](#single-app-variants) below—Homarr's Import Review requires binding every integration source declared in a manifest.
- **Viewers need full access to the bound integrations.** Homarr only runs integration requests for signed-in users with `full` integration access, so the widget will not load for guests on public boards or users with limited access.
- Optional clickable links require browser-reachable `http://` or `https://` Sonarr/Radarr URLs (no query string or fragment).

## Install

1. Download [widget.json](widget.json) (or a single-app manifest under `variants/`).
2. In Homarr, open **Management → Custom Widgets → Import** and select `widget.json`.
3. In the import review, confirm the widget is strictly read-only (`HTTP methods: GET`, `Required board permissions: VIEW`) and bind your saved **Sonarr** (`default`) and **Radarr** (`radarr`) integrations.
4. Add **Arr Health Monitor** to your board and resize to roughly **6×4** (**Expanded**) or **4×2** (**Compact**).
5. Open **Edit item** to customize options:
   - Choose **Problems only** or **Full overview**, and **Expanded** or **Compact** layout.
   - Optionally enter your browser-reachable **Sonarr URL** and **Radarr URL** for direct links to `/system/status` and `/activity/queue`.
   - Set Homarr's built-in **Refresh interval** to **30–60 seconds** (backed by server-side caching: 30s queue, 60s health).

## Single-app variants

Homarr `v2.17.x` keeps the **Import** button disabled until every declared integration source is bound. If you run only one app, import the matching single-app manifest instead of the unified manifest:

- [variants/sonarr-only/widget.json](variants/sonarr-only/widget.json) — Sonarr only (1 integration source, 2 `GET` queries)
- [variants/radarr-only/widget.json](variants/radarr-only/widget.json) — Radarr only (1 integration source, 2 `GET` queries)

Both are generated directly from [widget.json](widget.json) via `python scripts/build_variants.py` with unused options and request bindings cleanly removed.

## Options

| Option | Default | What it does |
| --- | --- | --- |
| Display mode | Problems only | *Problems only* shows health alerts and stuck/failed queue items (or a green **All clear** banner). *Full overview* also shows active healthy downloads with progress bars. |
| Layout | Expanded | *Expanded* shows multi-line reasons and download client chips (~6×4). *Compact* shows dense single-line triage rows with full reasons on hover (~4×2). |
| Apps to display | Sonarr & Radarr | Show both apps, or filter the tile to Sonarr only or Radarr only *(unified manifest only)*. |
| Flag waiting-to-import items | Off | Highlights `importPending` queue items as warnings even when `trackedDownloadStatus` is `ok`. Items with warning/error status or status messages are always shown. |
| Show low-severity notices | Off | Includes `notice`-level `/api/v3/health` entries in addition to warnings and errors. |
| Max items shown | 10 | Caps rendered alert/queue rows (`5`, `8`, `10`, `12`, `15`) to stay comfortably within Homarr's render budget; extra items are counted in the footer. |
| Show brand app & client icons | On | Loads official app & download client SVGs from `homarr-labs/dashboard-icons`. Turn off for built-in Tabler icons only (zero external image requests). |
| Sonarr URL (for links) | Empty | Browser-reachable Sonarr URL (e.g. `https://sonarr.example.com`) for clickable `/system/status` and `/activity/queue` links. |
| Radarr URL (for links) | Empty | Browser-reachable Radarr URL (e.g. `https://radarr.example.com`) for clickable `/system/status` and `/activity/queue` links. |
| Show queue totals & footer links | On | Displays total queue counts (including partial-fetch and overflow notices) and direct Sonarr/Radarr links at the bottom of the tile. |

## Custom CSS hooks

Custom widgets cannot define CSS classes, so key elements expose `data-arr-health` and `data-severity` attributes for **Board settings → Custom CSS**:

| Selector | Element |
| --- | --- |
| `[data-arr-health="header"]` | Top app status pill bar and refresh button |
| `[data-arr-health="app-pill"]` | Sonarr / Radarr header status pill |
| `[data-arr-health="unavailable"]` | Full-widget error alert when all monitored apps fail |
| `[data-arr-health="partial-error"]` | Inline error alert when one app is down/partial while the other remains live |
| `[data-arr-health="all-clear"]` | Green "All clear" healthy banner |
| `[data-arr-health="partly-checked"]` | Blue "No problems found so far" banner when more queue items exist beyond the checked page |
| `[data-arr-health="section-health"]` | System Health section wrapper |
| `[data-arr-health="section-queue-problems"]` | Queue Attention Needed section wrapper |
| `[data-arr-health="section-active"]` | Active Downloads section wrapper |
| `[data-arr-health="health-row"]` | Individual health alert (`data-severity="error" \| "warning" \| "notice"`) |
| `[data-arr-health="queue-row"]` | Stuck/failed queue row (`data-severity="error" \| "warning"`) |
| `[data-arr-health="active-row"]` | Active download row (`data-severity="active"`) |
| `[data-arr-health="client-chip"]` | Download client badge (SABnzbd, qBittorrent, etc.) |
| `[data-arr-health="footer"]` | Footer queue total and app links |

## Troubleshooting

| What you see | Fix |
| --- | --- |
| Import button stays disabled | Scroll down in Import Review and bind both **Sonarr** and **Radarr** integrations—or import a single-app manifest from `variants/`. |
| *Couldn't load Sonarr or Radarr data* | Confirm each integration passes its connection test under **Management → Integrations**, and verify the signed-in viewer has **full integration access**. |
| Widget fails for guests on a public board | Expected Homarr limitation: integration-backed custom widgets require signed-in viewers with `full` integration access. |
| Footer shows *"40 checked"* or *"80 checked"* | Each queue query fetches `pageSize=40` per app (up to 80 combined) without nested series/movie objects to stay well under Homarr's 1 MiB response cap and template evaluation limits. |
| Clicking Sonarr/Radarr does nothing | Enter a browser-reachable `http://` or `https://` base URL (without query strings or `#` fragments) in **Sonarr URL** / **Radarr URL** under widget settings. |
| Workbench shows `UNKNOWN_MANTINE_PROP` warnings | Expected informational notices for the `data-arr-health` and `data-severity` Custom CSS hooks; Homarr passes them through to the DOM cleanly. |

## Local Development & Testing

Run all variant sync, privacy/schema guardrails, budget telemetry, mock fixture checks, and unit tests:

```powershell
python scripts/run_checks.py
```

Run the real Homarr renderer suite against all three manifests (requires `git`, Node 22+, and `bun`; the first run clones Homarr `v2.17.1` and installs packages into `.homarr-src/`):

```powershell
python scripts/render_check.py
```

Run the isolated local mock Sonarr (`:8989`) & Radarr (`:7878`) server to test every state against a local Homarr container without touching production:

```powershell
python tests/mock_arr_server.py --scenario warning
# Other scenarios: healthy, empty, partial-outage, auth-error, stress-25
```

## Known limits

- Strictly read-only in v1.0 (no queue removal, blocklist, or retry actions).
- Checks up to `pageSize=40` queue records per app (80 combined). Sonarr lists a season pack once per episode, so the widget groups each download into one row; footer totals still count every episode, like Sonarr does. It shows up to `15` rows per tile, and up to `8` downloads and `6` health alerts per app when both apps are displayed, to stay comfortably inside Homarr's response and template evaluation budgets.
- Integration-backed requests require signed-in viewers with `full` integration access (no anonymous guest access).
- Hover tooltips (`title`) do not appear on touch screens.
- English labels only.

## Credits

- App and download client icons from [homarr-labs/dashboard-icons](https://github.com/homarr-labs/dashboard-icons).

## License

[MIT](LICENSE)
