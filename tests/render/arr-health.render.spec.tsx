// @vitest-environment jsdom
// Renders widget.json with Homarr's real JSX interpreter, bindings and limits.
// scripts/render_check.py copies this into packages/widgets/src/custom-api/ of a Homarr checkout.
import { readFileSync } from "node:fs";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { MantineProvider } from "@mantine/core";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { createCustomJsxComponents } from "@homarr/custom-widgets/jsx";
import { CustomJsxRenderer, CustomWidgetRuntimeProvider } from "@homarr/custom-widgets/runtime";
import { workshopSubmissionInputSchema } from "@homarr/workshop/schema";
import { SAFE_BINDINGS } from "./jsx-components";

const repo = process.env.ARR_REPO!;
const fixtures = JSON.parse(readFileSync(process.env.ARR_FIXTURES!, "utf8"));
const FILES = ["widget.json", "variants/sonarr-only/widget.json", "variants/radarr-only/widget.json"];
const load = (file: string) => JSON.parse(readFileSync(`${repo}/${file}`, "utf8"));
const PAGE = Number(load("widget.json").requests.sonarrQueue.query.pageSize);

(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
const media = { matches: false, media: "", addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} };
window.matchMedia = vi.fn().mockImplementation(() => media) as never;
const components = createCustomJsxComponents({ TablerIcon: (() => null) as never, copyLabels: { copy: "Copy", copied: "Copied" } });
const messages: any = {
  refresh: "Refresh",
  noTemplate: "NO_TEMPLATE",
  templateWarnings: (n: number) => `TEMPLATE_WARNINGS ${n}`,
  bindingTypeConflict: () => "BINDING_CONFLICT",
};

type Reply = [code: number, health: unknown, queue: any];
// Trims the page the way the real API does: pageSize applies, totalRecords stays.
const page = (q: any) => (Array.isArray(q?.records) ? { ...q, records: q.records.slice(0, PAGE) } : q);

async function draw(file: string, replies: { sonarr: Reply; radarr: Reply }, options: Record<string, unknown> = {}) {
  const widget = load(file);
  const data: any = {};
  const status: any = {};
  for (const id of Object.keys(widget.requests)) {
    const [code, health, queue] = replies[id.startsWith("sonarr") ? "sonarr" : "radarr"];
    const ok = code < 400;
    const body = id.endsWith("Health") ? health : page(queue);
    data[id] = ok ? JSON.parse(JSON.stringify(body)) : null; // clone: Homarr rejects shared references
    status[id] = { loading: false, ok, status: code, error: ok ? undefined : `HTTP ${code}` };
  }
  const defaults = Object.fromEntries(Object.entries<any>(widget.options).map(([k, v]) => [k, v.default]));
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  await act(async () =>
    root.render(
      <QueryClientProvider client={new QueryClient()}>
        <MantineProvider>
          <CustomWidgetRuntimeProvider itemId="i" isEditMode={false} requestCapabilities={[]} port={{} as never} messages={messages}>
            <CustomJsxRenderer
              template={widget.template}
              data={data}
              status={status}
              options={{ ...defaults, ...options }}
              components={components}
              createBindings={SAFE_BINDINGS}
              messages={messages}
            />
          </CustomWidgetRuntimeProvider>
        </MantineProvider>
      </QueryClientProvider>,
    ),
  );
  const text = host.textContent ?? "";
  await act(async () => root.unmount());
  host.remove();
  return text;
}

const BROKEN = /RUNTIME_RENDER_ERROR|TEMPLATE_WARNINGS|BINDING_CONFLICT/;
const LINKS = { sonarrUrl: "https://sonarr.example.com", radarrUrl: "https://radarr.example.com" };
const MODES = [
  {},
  { layoutDensity: "compact", maxItems: "15", ...LINKS },
  { displayMode: "overview", maxItems: "15", showNotices: true, ...LINKS },
];
const item = (i: number, extra = {}) => ({
  id: i + 1, seriesId: 1, movieId: 1, title: `Release ${i}`, size: 100, sizeleft: 50, timeleft: "00:01:00",
  status: "downloading", trackedDownloadStatus: "ok", trackedDownloadState: "downloading", statusMessages: [],
  downloadClient: "qBittorrent", protocol: "torrent", quality: { quality: { name: "WEBDL-1080p" } }, ...extra,
});
const queue = (n: number, extra = {}, total = n): Reply => [200, [], { totalRecords: total, records: Array.from({ length: n }, (_, i) => item(i, extra)) }];
const EMPTY = queue(0);

describe.each(FILES)("%s", (file) => {
  it("is accepted by the Workshop", () => {
    const content = readFileSync(`${repo}/${file}`, "utf8");
    const { name, description } = JSON.parse(content);
    expect(workshopSubmissionInputSchema.safeParse({ type: "customWidget", title: name, description, content }).error).toBeUndefined();
  });

  it.each(Object.keys(fixtures))("renders mock scenario %s within limits", async (scenario) => {
    for (const mode of MODES) expect(await draw(file, fixtures[scenario], mode)).not.toMatch(BROKEN);
  });

  it("survives full pages of stuck 24-episode season packs plus health alerts", async () => {
    const packs = (): Reply => {
      const reply = queue(60, { status: "completed", trackedDownloadStatus: "warning", trackedDownloadState: "importBlocked",
        statusMessages: Array.from({ length: 24 }, (_, e) => ({ title: `E${e}`, messages: [`Not an upgrade ${e}`, `Not found in release ${e}`] })) }, 60);
      reply[1] = Array.from({ length: 25 }, (_, h) => ({ id: h, source: `Check${h}`, type: "warning", message: "Problem", wikiUrl: "https://wiki.servarr.com/x" }));
      return reply;
    };
    for (const mode of MODES) expect(await draw(file, { sonarr: packs(), radarr: packs() }, mode)).not.toMatch(BROKEN);
  });

  it("only says All clear when the whole queue was checked", async () => {
    expect(await draw(file, { sonarr: queue(3), radarr: queue(3) })).toContain("All clear");
    const text = await draw(file, { sonarr: queue(60), radarr: queue(60) });
    expect(text).not.toMatch(BROKEN);
    expect(text).not.toContain("All clear");
    expect(text).not.toContain("· OK");
    expect(text).toContain(`Checked ${file === "widget.json" ? PAGE * 2 : PAGE} of`);
  });

  it("treats a 200 response with the wrong shape as an error", async () => {
    const login: Reply = [200, "<html>login</html>", "<html>login</html>"];
    const text = await draw(file, { sonarr: login, radarr: login });
    expect(text).not.toContain("All clear");
    expect(text).toContain("Unexpected response");
  });

  it("ignores a normal import but flags an unavailable client", async () => {
    const pending = queue(1, { status: "completed", trackedDownloadState: "importPending" });
    expect(await draw(file, { sonarr: pending, radarr: pending })).toContain("All clear");
    expect(await draw(file, { sonarr: pending, radarr: pending }, { flagImportPending: true })).toContain("IMPORT PENDING");
    const offline = queue(1, { status: "downloadClientUnavailable" });
    expect(await draw(file, { sonarr: offline, radarr: offline })).toContain("Download client unavailable");
    const paused = queue(1, { status: "paused" });
    expect(await draw(file, { sonarr: paused, radarr: EMPTY })).not.toContain("running normally");
  });

  // Sonarr v3/v4 returns one queue record per episode, all sharing the pack's downloadId.
  const pack = (n: number, extra = {}) =>
    Array.from({ length: n }, (_, i) => item(i, { title: "Show.S01", downloadId: "PACK", ...extra }));
  const reply = (records: any[]): Reply => [200, [], { totalRecords: records.length, records }];

  it("shows a stuck season pack as one issue", async () => {
    const stuck = reply(pack(24, { status: "completed", trackedDownloadStatus: "warning", trackedDownloadState: "importBlocked" }));
    const text = await draw(file, { sonarr: stuck, radarr: stuck });
    expect(text).toContain("1 issue");
    expect(text).toContain("24 episodes");
    expect(text.split("Show.S01").length - 1).toBe(file === "widget.json" ? 2 : 1);
  });

  it("finds a stalled download queued behind a healthy season pack", async () => {
    const mixed = reply([...pack(24), item(99, { title: "Stalled one", downloadId: "X", status: "warning", timeleft: null })]);
    const text = await draw(file, { sonarr: mixed, radarr: mixed });
    expect(text).toContain("Stalled one");
    expect(text).toContain("1 issue");
  });

  it("calls a healthy season pack All clear", async () => {
    expect(await draw(file, { sonarr: reply(pack(24)), radarr: reply(pack(24)) })).toContain("All clear");
  });

  it("marks issue counts as partial and formats multi-day time left", async () => {
    const partial = queue(60);
    partial[2].records[0] = item(0, { status: "warning" });
    expect(await draw(file, { sonarr: partial, radarr: partial })).toContain("1+ issues");
    const slow = queue(1, { timeleft: "3.04:12:33.1234567" });
    expect(await draw(file, { sonarr: slow, radarr: slow }, { displayMode: "overview" })).toContain("3d 04:12:33");
  });
});
