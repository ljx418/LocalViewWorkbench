import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import test from "node:test";
import { emptySpec } from "./domain";
import { ApiError } from "./api";

/**
 * The actual App, driven with deferred answers.
 *
 * The reviewer's own driver is reused: the real App source is transformed and
 * rendered against a small hook driver, so the ordering of the production
 * code is exercised and not a mirror of it.
 */
const require = createRequire(import.meta.url);
const here = path.dirname(new URL(import.meta.url).pathname);
const modules = path.resolve(here, "..", "node_modules");

const { transformSync } = require(path.join(modules, "esbuild"));
const React = require(path.join(modules, "react", "jsx-runtime"));

type Deferred = { resolve: (value: unknown) => void; reject: (reason: unknown) => void };

function buildDriver(deferDocuments = false) {
  const state: unknown[] = [];
  const effects: Array<() => void> = [];
  const intervals = new Map<number, { fn: () => void; ms: number }>();
  const requests: Record<string, Deferred[]> = {
    locations: [], comfy: [], runtime: [], apply: [], cleanup: [], readiness: [], upload: [], jobs: [],
    source: [], save: [], previews: [], compiles: [], imports: [],
    documents: [], document: [], history: [],
  };
  const saves: unknown[] = [];
  const historyIds: string[] = [];
  const compileBodies: unknown[] = [];
  const importBodies: unknown[] = [];
  let cursor = 0;
  let intervalId = 0;
  let tree: unknown;

  const defer = (kind: string) => new Promise<unknown>((resolve, reject) => {
    requests[kind].push({ resolve, reject } as Deferred);
  });
  const mocks = {
    ApiError,
    listWorkbenchDocuments: () => deferDocuments ? defer("documents") : Promise.resolve({ items: [], next_cursor: null }),
    getWorkbenchDocument: () => defer("document"),
    listWorkbenchRevisions: (id: string) => { historyIds.push(id); return defer("history"); },
    getComfySource: () => defer("source"),
    compilePrompt: (...args: unknown[]) => { compileBodies.push(args); return defer("compiles"); },
    importV0Document: (...args: unknown[]) => { importBodies.push(args); return defer("imports"); },
    saveWorkbenchDocument: (request: unknown) => { saves.push(request); return defer("save"); },
    getEngineLocations: () => defer("locations"),
    getEnginePreviewStatus: () => defer("comfy"),
    getRuntimeStatus: () => defer("runtime"),
    applyEngineConnection: () => defer("apply"),
    cleanupResources: () => defer("cleanup"),
    getReadiness: () => defer("readiness"),
    uploadMedia: () => defer("upload"),
    startAnalysis: () => defer("jobs"),
    startEnginePreview: () => defer("previews"),
    cancelJob: () => { throw new Error("an accepted job must not be cancelled by a metadata failure"); },
  };
  const hooks = {
    useState(initial: unknown) {
      const index = cursor++;
      if (!(index in state)) state[index] = typeof initial === "function" ? (initial as () => unknown)() : initial;
      return [state[index], (next: unknown) => {
        state[index] = typeof next === "function" ? (next as (value: unknown) => unknown)(state[index]) : next;
      }];
    },
    useRef(initial: unknown) {
      const index = cursor++;
      if (!(index in state)) state[index] = { current: initial };
      return state[index];
    },
    useCallback(fn: unknown) { return fn; },
    useMemo(fn: () => unknown) { return fn(); },
    useEffect(fn: () => (void | (() => void)), dependencies: unknown[]) {
      const index = cursor++;
      const previous = state[index] as { deps?: unknown[] } | undefined;
      if (previous && previous.deps && previous.deps.every((value, position) => Object.is(value, dependencies[position]))) return;
      effects.push(() => { state[index] = { deps: dependencies }; fn(); });
    },
  };
  (globalThis as unknown as { window: unknown }).window = {
    setInterval(fn: () => void, ms: number) { const id = ++intervalId; intervals.set(id, { fn, ms }); return id; },
    clearInterval(id: number) { intervals.delete(id); },
    addEventListener() {}, removeEventListener() {},
    confirm: () => true,
  };
  const Preview = function Preview() { return null; };
  const cache = new Map<string, unknown>();
  const load = (name: string): unknown => {
    if (name === "react") return hooks;
    if (name === "react/jsx-runtime") return React;
    if (name === "./api") return mocks;
    if (name === "./EnginePreviewPanel") return { EnginePreview: Preview };
    if (cache.has(name)) return cache.get(name);
    const loader = name === "./App" ? "tsx" : "ts";
    const code = transformSync(fs.readFileSync(path.join(here, `${name}.${loader}`), "utf8"),
      { loader, format: "cjs", jsx: "automatic" }).code;
    const mod = { exports: {} as Record<string, unknown> };
    new Function("require", "module", "exports", code)(load, mod, mod.exports);
    cache.set(name, mod.exports);
    return mod.exports;
  };
  const { App } = load("./App") as { App: () => unknown };

  const draw = () => {
    cursor = 0;
    tree = (App as () => unknown)();
    for (const effect of effects.splice(0)) effect();
  };
  const tick = async () => { await new Promise((resolve) => setImmediate(resolve)); draw(); };
  const find = (match: (node: any) => boolean, node: any = tree, depth = 0): any => {
    if (depth > 60 || node == null) return undefined;
    if (Array.isArray(node)) {
      for (const child of node) { const found = find(match, child, depth + 1); if (found) return found; }
      return undefined;
    }
    if (node?.props) {
      if (match(node)) return node;
      return node.props.children != null ? find(match, node.props.children, depth + 1) : undefined;
    }
    return undefined;
  };
  const id = (name: string) => find((node) => node.props["data-testid"] === name);
  const text = (node: any, depth = 0): string => {
    if (depth > 60 || node == null) return "";
    if (Array.isArray(node)) return node.map((child: any) => text(child, depth + 1)).join("");
    if (typeof node === "string") return node;
    return node?.props ? text(node.props.children, depth + 1) : "";
  };
  const click = (name: string) => {
    assert.equal(id(name).props.disabled, false, `${name} must be enabled`);
    id(name).props.onClick();
    draw();
  };
  const select = (value: string) => {
    assert.equal(id("environment-select").props.disabled, false);
    id("environment-select").props.onChange({ target: { value } });
    draw();
  };
  const reset = () => {
    state.length = 0; effects.length = 0; intervals.clear();
    for (const queue of Object.values(requests)) queue.length = 0;
  };
  const poll = (ms: number) => [...intervals.values()].find((entry) => entry.ms === ms)!.fn;

  // A test seam for the frozen provider behaviour of the deferred route.
  //
  // CHANGE-COMFY-PRIMARY-01 moved the deferred engine out of the user facing
  // switch, so the provider behaviour of that route is reached through the
  // internal state of the page instead. The seam lives in this test file
  // only; the product code is not changed for it and the route stays
  // unreachable for a user.
  const engineStateIndex = (() => {
    const source = fs.readFileSync(path.join(here, "App.tsx"), "utf8");
    const body = source.slice(source.indexOf("export function App() {"));
    const before = body.slice(0, body.indexOf("const [engine, setEngine]"));
    return (before.match(/\buse(State|Ref|Callback|Memo|Effect)\s*(<[^()]*>)?\(/g) || []).length;
  })();
  const forceEngine = (value: "comfy" | "ollama") => {
    state[engineStateIndex] = value;
    for (const entry of state) {
      if (entry && typeof entry === "object" && "current" in entry
          && ((entry as { current: unknown }).current === "comfy"
              || (entry as { current: unknown }).current === "ollama")) {
        (entry as { current: unknown }).current = value;
      }
    }
    draw();
  };

  // Render the actual child entry from the CURRENT App props. This seam
  // tests admission before any request is accepted; it does not simulate
  // a browser, child lifecycle, polling, model output or resource release.
  const previewControl = () => {
    const props = find((node: any) => typeof node.props?.onAdopt === "function").props;
    const code = transformSync(fs.readFileSync(path.join(here, "EnginePreviewPanel.tsx"), "utf8"),
      { loader: "tsx", format: "cjs", jsx: "automatic" }).code;
    const mod = { exports: {} as Record<string, any> };
    const entryHooks = {
      useState: (value: unknown) => [typeof value === "function" ? (value as () => unknown)() : value, () => {}],
      useRef: (value: unknown) => ({ current: value }),
      useCallback: (fn: unknown) => fn,
      useEffect: () => {},
    };
    new Function("require", "module", "exports", code)(
      (name: string) => name === "react" ? entryHooks : load(name), mod, mod.exports);
    return find((node: any) => node.props?.["data-testid"] === "engine-preview-run",
      mod.exports.EnginePreview(props));
  };

  return { requests, saves, historyIds, compileBodies, importBodies, draw, tick, id, text, click, select, reset, poll, find, forceEngine, previewControl };
}

const LOCATIONS = {
  locations: [{ id: "configured", label: "已配置", root: "/tmp/comfy", available: true },
    { id: "local-comfy", label: "本机 ComfyUI 安装目录", root: "/mnt/c/ComfyUI-aki-v2/ComfyUI", available: true }],
  current: { root_id: "local-comfy", endpoint: "http://127.0.0.1:8188", enabled: true, revision: 1 },
  recommended_engine: "comfy",
};

const RUNTIME = {
  ollama: { reachable: true, model_ready: true, model: "fixture", reason: null, model_loaded: false,
    state: "external", managed: false },
  actions: { can_start: false, can_reset: false, can_stop: false },
};

const UNAVAILABLE = { code: "SERVICE_UNAVAILABLE", message: "fixture failed read" };

function chooseImage(driver: ReturnType<typeof buildDriver>) {
  driver.id("image-input").props.onChange({ target: { files: [new File(["sample"], "sample.png")], value: "" } });
  driver.draw();
}

test("the pre-admission of an analysis follows the current state", async () => {
  const driver = buildDriver();
  driver.draw();
  // The initial selection resolves to Comfy, then the user picks Ollama.
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  driver.forceEngine("ollama");
  driver.requests.runtime.shift()!.resolve(RUNTIME);
  await driver.tick();
  // A readiness answer is held while a newer runtime read fails.
  chooseImage(driver);
  assert.equal(driver.id("analyze").props.disabled, false);
  driver.click("analyze");
  assert.equal(driver.requests.readiness.length, 1);
  assert.equal(driver.requests.jobs.length, 0);
  driver.poll(3000)();
  driver.requests.runtime.shift()!.reject(UNAVAILABLE);
  await driver.tick();
  assert.equal(driver.id("analyze").props.disabled, true);
  // The old readiness answer arrives afterwards.
  driver.requests.readiness.shift()!.resolve({ ready: true, model: "fixture", reason: null, loaded: false });
  await driver.tick();
  assert.equal(driver.requests.upload.length, 0, "no upload after a newer negative observation");
  assert.equal(driver.requests.jobs.length, 0, "no job after a newer negative observation");
});

test("an upload that is held by a newer failure creates no job", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  driver.forceEngine("ollama");
  driver.requests.runtime.shift()!.resolve(RUNTIME);
  await driver.tick();
  chooseImage(driver);
  driver.click("analyze");
  driver.requests.readiness.shift()!.resolve({ ready: true, model: "fixture", reason: null, loaded: false });
  await driver.tick();
  assert.equal(driver.requests.upload.length, 1);
  // The upload is held while a newer metadata read fails.
  driver.poll(3000)();
  driver.requests.runtime.shift()!.reject(UNAVAILABLE);
  await driver.tick();
  driver.requests.upload.shift()!.resolve({ id: "fixture-media", kind: "image", sha256: "fixture" });
  await driver.tick();
  assert.equal(driver.requests.jobs.length, 0, "no job after a newer negative observation");
});

test("a healthy preflight reaches the creation and an accepted job survives a later failure", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  driver.forceEngine("ollama");
  driver.requests.runtime.shift()!.resolve(RUNTIME);
  await driver.tick();
  chooseImage(driver);
  driver.click("analyze");
  driver.requests.readiness.shift()!.resolve({ ready: true, model: "fixture", reason: null, loaded: false });
  await driver.tick();
  driver.requests.upload.shift()!.resolve({ id: "fixture-media", kind: "image", sha256: "fixture" });
  await driver.tick();
  assert.equal(driver.requests.jobs.length, 1, "a healthy preflight creates the job");
  // The accepted job is not abandoned by a later metadata failure.
  driver.requests.jobs.shift()!.resolve({ id: "fixture-job", status: "queued", resource_state: "unknown",
    result_ref: null, error_code: null });
  await driver.tick();
  driver.poll(3000)();
  driver.requests.runtime.shift()!.reject(UNAVAILABLE);
  await driver.tick();
  assert.equal(driver.id("analyze").props.disabled, true, "the new analysis is closed");
});

const UNAVAILABLE_DTO = {
  ollama: { reachable: false, model_ready: false, model: "fixture", reason: "OLLAMA_UNAVAILABLE",
    model_loaded: false, state: "stopped", managed: false },
  actions: { can_start: true, can_reset: false, can_stop: false },
};

const MISSING_MODEL_DTO = {
  ollama: { reachable: true, model_ready: false, model: "fixture", reason: "MODEL_NOT_INSTALLED",
    model_loaded: false, state: "external", managed: false },
  actions: { can_start: false, can_reset: false, can_stop: false },
};

async function ollamaReady(driver: ReturnType<typeof buildDriver>) {
  driver.draw();
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  driver.forceEngine("ollama");
  driver.requests.runtime.shift()!.resolve(RUNTIME);
  await driver.tick();
}

test("an accepted negative observation invalidates the pending preparation", async () => {
  const driver = buildDriver();
  await ollamaReady(driver);
  chooseImage(driver);
  driver.click("analyze");
  driver.requests.readiness.shift()!.resolve({ ready: true, model: "fixture", reason: null, loaded: false });
  await driver.tick();
  assert.equal(driver.requests.upload.length, 1);
  // The upload is held while an accepted but unavailable answer arrives and
  // the provider recovers afterwards.
  driver.poll(3000)();
  driver.requests.runtime.shift()!.resolve(UNAVAILABLE_DTO);
  await driver.tick();
  driver.poll(3000)();
  driver.requests.runtime.shift()!.resolve(RUNTIME);
  await driver.tick();
  driver.requests.upload.shift()!.resolve({ id: "fixture-media", kind: "image", sha256: "fixture" });
  await driver.tick();
  assert.equal(driver.requests.jobs.length, 0, "an accepted negative observation invalidates the preparation");
});

test("an accepted answer without a ready model invalidates the pending preparation", async () => {
  const driver = buildDriver();
  await ollamaReady(driver);
  chooseImage(driver);
  driver.click("analyze");
  driver.requests.readiness.shift()!.resolve({ ready: true, model: "fixture", reason: null, loaded: false });
  await driver.tick();
  assert.equal(driver.requests.upload.length, 1);
  driver.poll(3000)();
  driver.requests.runtime.shift()!.resolve(MISSING_MODEL_DTO);
  await driver.tick();
  driver.poll(3000)();
  driver.requests.runtime.shift()!.resolve(RUNTIME);
  await driver.tick();
  driver.requests.upload.shift()!.resolve({ id: "fixture-media", kind: "image", sha256: "fixture" });
  await driver.tick();
  assert.equal(driver.requests.jobs.length, 0, "a missing model invalidates the preparation");
});

test("repeated positive observations keep a slow preparation alive", async () => {
  const driver = buildDriver();
  await ollamaReady(driver);
  chooseImage(driver);
  driver.click("analyze");
  driver.requests.readiness.shift()!.resolve({ ready: true, model: "fixture", reason: null, loaded: false });
  await driver.tick();
  assert.equal(driver.requests.upload.length, 1);
  // Positive polls do not invalidate the preparation.
  for (let round = 0; round < 2; round += 1) {
    driver.poll(3000)();
    driver.requests.runtime.shift()!.resolve(RUNTIME);
    await driver.tick();
  }
  driver.requests.upload.shift()!.resolve({ id: "fixture-media", kind: "image", sha256: "fixture" });
  await driver.tick();
  assert.equal(driver.requests.jobs.length, 1, "a positive poll does not invalidate a slow preparation");
});

// ---------------------------------------------------------------------------
// CHANGE-COMFY-PRIMARY-01: Comfy is the primary route of this page and the
// deferred engine is not selectable.
// ---------------------------------------------------------------------------

test("the first screen names the primary route while the selection is still unresolved", () => {
  const driver = buildDriver();
  driver.draw();
  // The metadata read of the service is still pending, so the engine state is
  // not resolved yet. The badge must not name the deferred engine.
  assert.equal(driver.requests.locations.length, 1, "the metadata read is still pending");
  assert.equal(driver.text(driver.id("environment-current")), "ComfyUI",
    "the badge shares the effective judgment of the page");
  assert.equal(driver.id("environment-select").props.value, "comfy");
  assert.equal(driver.requests.runtime.length, 0, "the deferred engine is never probed");
});

test("the page starts on Comfy and a recommendation of the deferred engine does not move it", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.resolve({ ...LOCATIONS, recommended_engine: "ollama" });
  await driver.tick();
  assert.equal(driver.id("environment-select").props.value, "comfy");
  assert.equal(driver.text(driver.id("environment-current")), "ComfyUI");
  assert.equal(driver.requests.runtime.length, 0, "the deferred engine is never probed");
  assert.equal(driver.id("analyze"), undefined, "the deferred surface is not shown");
});

test("a failed metadata read keeps the page on the primary route", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.reject(UNAVAILABLE);
  await driver.tick();
  assert.equal(driver.id("environment-select").props.value, "comfy");
  assert.equal(driver.requests.runtime.length, 0, "no probe of the deferred engine");
  assert.equal(driver.id("analyze"), undefined, "the deferred surface is not shown");
});

test("the option of the deferred engine is disabled and says that it is planned for V3", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  const options = (driver.id("environment-select").props.children as any[]).flat()
    .filter((child: any) => child?.props?.value);
  const deferred = options.find((option: any) => option.props.value === "ollama");
  assert.ok(deferred, "the option of the deferred engine is still in the panel");
  assert.equal(deferred.props.disabled, true, "the deferred engine is not selectable");
  assert.match(driver.text(deferred), /V3兼容规划，当前暂停/);
  const primary = options.find((option: any) => option.props.value === "comfy");
  assert.equal(primary.props.disabled, undefined, "the primary route stays selectable");
});

test("a request for the deferred engine is refused and the page stays on Comfy", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  driver.select("ollama");
  assert.equal(driver.id("environment-select").props.value, "comfy",
    "the deferred route is never entered");
  assert.equal(driver.requests.runtime.length, 0, "the deferred engine is never probed");
  const note = driver.find((node: any) => node?.props?.className === "environment-note"
    && typeof node.props.children === "string"
    && node.props.children.includes("V3兼容规划，当前暂停"));
  assert.ok(note, "the refusal is shown instead of a silent no-op");
});

test("the manual draft is not touched by the route policy", async () => {
  const driver = buildDriver();
  driver.draw();
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  const draft = () => driver.find((node: any) => node?.props?.id === "draft-natural-zh");
  // The hook driver evaluates React lazy initializers, including the saved-draft context.
  const draftText = () => String(draft().props.value ?? "");
  assert.equal(draftText(), "");
  driver.select("ollama");
  assert.equal(draftText(), "", "a refused switch does not touch the draft");
  draft().props.onChange({ target: { value: "人工稿原文" } });
  driver.draw();
  driver.select("comfy");
  assert.equal(draftText(), "人工稿原文", "the draft keeps its text");
});

function sourceReply() {
  const editor = { naturalZh: "原始模型描述", naturalEn: "", imagePrompt: "图像提示", videoPrompt: "", negative: "模糊", tags: "" };
  const spec = { ...emptySpec("documentary"), text_zh: editor.naturalZh, negative: editor.negative };
  return { schema_version: "lvw.comfy-source/1", model_run: { id: "prv_one", job_id: "prv_one",
    attempt_id: "prompt_one", parsed_spec: spec, raw_response: "server raw", status: "succeeded" },
    job: { id: "prv_one", result_ref: "prv_one", attempt_id: "prompt_one", resource_state: "released" },
    engine_execution: { schema_version: "lvw.comfy-source/1", preview_id: "prv_one", prompt_id: "prompt_one",
      media_ref_id: "media_one", editor } };
}

test("Comfy adoption waits for server provenance and submits its actual source identity", async () => {
  const driver = buildDriver();
  driver.draw();
  const preview = driver.find((node: any) => typeof node.props?.onAdopt === "function");
  const adopting = preview.props.onAdopt({ naturalZh: "人工编辑的镜头卡片" }, "prv_one");
  driver.draw();
  assert.equal(driver.id("document-save").props.disabled, true);
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "");
  driver.requests.source.shift()!.resolve(sourceReply());
  await adopting;
  await driver.tick();
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "人工编辑的镜头卡片");
  driver.click("document-save");
  const request = driver.saves[0] as any;
  assert.equal(request.media_ref_id, "media_one");
  assert.equal(request.source.kind, "model_adopted");
  assert.equal(request.source.model_run_id, "prv_one");
  assert.equal("raw_response" in request.source, false);
  assert.equal(request.spec.domains.user_evidence.length, 0);
  assert.equal(request.editor.imagePrompt, "图像提示");
  // The request is intentionally left pending; no save success is claimed.
});

test("a delayed Comfy source response never overwrites a newer manual edit", async () => {
  const driver = buildDriver();
  driver.draw();
  const preview = driver.find((node: any) => typeof node.props?.onAdopt === "function");
  const adopting = preview.props.onAdopt({ naturalZh: "旧模型建议" }, "prv_one");
  driver.draw();
  driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value: "新的人工输入" } });
  driver.draw();
  driver.requests.source.shift()!.resolve(sourceReply());
  await adopting;
  await driver.tick();
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "新的人工输入");
  assert.match(driver.text(driver.id("document-state")), /冲突/);
  assert.equal(driver.saves.length, 0);
});

function manualDocument(id: string, text: string) {
  const spec = { ...emptySpec("realistic"), text_zh: text };
  return { schema_version: "lvw.workbench/1", shot: { id, title: id, media_ref_id: null, spec,
      etag: id + "-etag", head_revision_id: "rev_" + id },
    revision: { id: "rev_" + id, shot_id: id, parent_id: null, author: "human", spec_snapshot: spec,
      content_sha256: "a".repeat(64), created_at: "2026-11-30T00:00:00Z", source_run_id: null },
    editor: { naturalZh: text, naturalEn: "", imagePrompt: "", videoPrompt: "", negative: "", tags: "" },
    source: { origin_revision_id: null, model_run: null, job: null, snapshot_sha256: null },
    etag: id + "-etag", created_at: "2026-11-30T00:00:00Z", updated_at: "2026-11-30T00:00:00Z" };
}

test("a stale save list continuation cannot steal the opened document history", async () => {
  const driver = buildDriver(true);
  const a = manualDocument("shot_A", "A原文"), b = manualDocument("shot_B", "B原文");
  driver.draw();
  driver.requests.documents.shift()!.resolve({ items: [b], next_cursor: null });
  await driver.tick();
  driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value: "A原文" } });
  driver.draw();
  driver.click("document-save");
  driver.requests.save.shift()!.resolve(a);
  await driver.tick();
  assert.equal(driver.requests.documents.length, 1, "A list refresh is pending after A save ACK");
  driver.find((node: any) => node.type === "button" && node.props?.children === "shot_B").props.onClick();
  driver.draw();
  driver.requests.document.shift()!.resolve(b);
  await driver.tick();
  assert.deepEqual(driver.historyIds, ["shot_B"]);
  driver.requests.documents.shift()!.resolve({ items: [a, b], next_cursor: null });
  await driver.tick();
  assert.deepEqual(driver.historyIds, ["shot_B"], "stale A must never acquire a history token");
  driver.requests.history.shift()!.resolve({ items: [b], next_cursor: null });
  await driver.tick();
  assert.match(driver.text(driver.id("document-history")), /vshot_B/);
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "B原文");
});

test("an unknown preview resource release still permits manual document save", () => {
  const driver = buildDriver();
  driver.draw();
  driver.find((node: any) => typeof node.props?.onStateChange === "function").props.onStateChange({ busy: false, locked: true });
  driver.draw();
  driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value: "资源未知时的人工稿" } });
  driver.draw();
  assert.equal(driver.id("document-save").props.disabled, false);
  driver.click("document-save");
  assert.equal((driver.saves[0] as any).editor.naturalZh, "资源未知时的人工稿");
  assert.equal((driver.saves[0] as any).source.kind, "manual");
  assert.equal(driver.requests.jobs.length, 0);
});

async function readyComfy(driver: ReturnType<typeof buildDriver>) {
  driver.requests.locations.shift()!.resolve(LOCATIONS);
  await driver.tick();
  driver.requests.comfy.shift()!.resolve({
    connection: LOCATIONS.current,
    service_state: "online", path_state: "configured", model_state: "registered",
    queue_busy: false, admission_blocked: false,
    effective_readiness: { image: true, video: true },
  });
  await driver.tick();
  chooseImage(driver);
  assert.equal(driver.previewControl().props.disabled, false, "ready idle entry is usable before document operation");
}

for (const outcome of ["success", "failure"] as const) {
  test(`a pending save blocks the actual preview entry until save ${outcome}`, async () => {
    const driver = buildDriver();
    driver.draw();
    await readyComfy(driver);
    driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value: "保存中的人工稿" } });
    driver.draw();
    driver.click("document-save");
    assert.equal(driver.requests.save.length, 1, "hold the real App save ACK");
    const blocked = driver.previewControl();
    assert.equal(blocked.props.disabled, true);
    // Exercise the child handler too: disabled UI and handler admission agree.
    await blocked.props.onClick();
    assert.equal(driver.requests.upload.length, 0);
    assert.equal(driver.requests.previews.length, 0);
    if (outcome === "success") driver.requests.save.shift()!.resolve(manualDocument("shot_saved", "保存中的人工稿"));
    else driver.requests.save.shift()!.reject({ code: "DATABASE_BUSY", message: "bounded fixture" });
    await driver.tick();
    assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "保存中的人工稿");
    const allowed = driver.previewControl();
    assert.equal(allowed.props.disabled, false);
    void allowed.props.onClick();
    assert.equal(driver.requests.upload.length, 1, "entry resumes and reaches production upload after settlement");
    driver.requests.upload.shift()!.resolve({ id: "med_ready" });
    await driver.tick();
    assert.equal(driver.requests.previews.length, 1, "actual child reaches create only after upload");
  });
}

test("a pending document load blocks the actual preview entry without changing the draft", async () => {
  const driver = buildDriver(true);
  const saved = manualDocument("shot_open", "原稿");
  driver.draw();
  driver.requests.documents.shift()!.resolve({ items: [saved], next_cursor: null });
  await readyComfy(driver);
  driver.find((node: any) => node.type === "button" && node.props?.children === "shot_open").props.onClick();
  driver.draw();
  assert.equal(driver.requests.document.length, 1);
  const blocked = driver.previewControl();
  assert.equal(blocked.props.disabled, true);
  await blocked.props.onClick();
  assert.equal(driver.requests.upload.length, 0);
  assert.equal(driver.requests.previews.length, 0);
  driver.requests.document.shift()!.reject({ code: "NOT_FOUND", message: "bounded fixture" });
  await driver.tick();
  assert.equal(driver.previewControl().props.disabled, false);
});

test("CPU compile uses current mode and a late result never replaces the newer draft", async () => {
  const driver = buildDriver();
  driver.draw();
  const edit = (value: string) => {
    driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value } }); driver.draw();
  };
  edit("编译前稿");
  driver.id("compile-mode").props.onChange({ target: { value: "cinematic" } }); driver.draw();
  driver.click("compile-run");
  assert.equal((driver.compileBodies[0] as any[])[0].mode, "cinematic");
  edit("在途新编辑");
  driver.requests.compiles.shift()!.resolve({ text: "晚到编译", warnings: [], template_version: "fixture-1" });
  await driver.tick();
  assert.equal(driver.id("compiled-result"), undefined);
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "在途新编辑");
  driver.click("compile-run");
  driver.requests.compiles.shift()!.resolve({ text: "当前编译副本", warnings: ["未翻译"], template_version: "fixture-2" });
  await driver.tick();
  assert.match(driver.text(driver.id("compiled-result")), /当前编译副本/);
  assert.equal(driver.requests.upload.length, 0);
  assert.equal(driver.requests.previews.length, 0);
});

test("late V0 import preserves edits and a normal import copy names the server source revision", async () => {
  const driver = buildDriver();
  driver.draw();
  const rawFile = '{\r\n"fixture":"雨后空镜"\r\n}';
  const file = new File([rawFile], "old.json", { type: "application/json" });
  driver.id("v0-import").props.onChange({ target: { files: [file], value: "" } });
  await driver.tick();
  assert.equal(driver.requests.imports.length, 1);
  assert.equal((driver.importBodies[0] as any[])[1], rawFile, "UTF8 and CRLF are passed byte-for-byte, no replacement or normalization");
  const imported = manualDocument("shot_imported", "导入文字");
  (imported.source as any).imported_source = { schema_version: "lvw.workbench.import/1", import_revision_id: imported.revision.id,
    v0_json: rawFile, sha256: "a".repeat(64), source_schema_version: "lvw.v0.result/1",
    imported_at: "2026-11-30T00:00:00Z", trust: "legacy_declarations_not_reverified" };
  driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value: "导入在途人工编辑" } });
  driver.draw();
  driver.requests.imports.shift()!.resolve(imported);
  await driver.tick();
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "导入在途人工编辑");
  assert.equal(driver.id("import-source"), undefined);
  driver.id("v0-import").props.onChange({ target: { files: [file], value: "" } });
  await driver.tick();
  driver.requests.imports.shift()!.resolve(imported);
  await driver.tick();
  assert.match(driver.text(driver.id("import-source")), /未重新核实/);
  // This is the existing-spec branch, not the empty initial draft.
  assert.equal(imported.shot.spec.mode, "realistic");
  driver.id("compile-mode").props.onChange({ target: { value: "cinematic" } }); driver.draw();
  driver.click("compile-run");
  assert.equal((driver.compileBodies[0] as any[])[0].mode, "cinematic");
  driver.requests.compiles.shift()!.resolve({ text: "电影模式", warnings: [], template_version: "cinematic-fixture" });
  await driver.tick();
  assert.match(driver.text(driver.id("compiled-result")), /cinematic-fixture/);
  assert.equal(imported.shot.spec.mode, "realistic", "original imported object must not be rewritten");
  driver.click("document-copy-new");
  driver.click("document-save");
  assert.equal((driver.saves[0] as any).restore_from_revision_id, imported.revision.id);
  assert.equal((driver.saves[0] as any).spec.mode, "cinematic");
  assert.equal((driver.saves[0] as any).source.kind, "manual");
  assert.equal((driver.saves[0] as any).source.model_run_id, null);
  const saved = { ...imported, shot: { ...imported.shot, id: "shot_human", spec: (driver.saves[0] as any).spec },
    revision: { ...imported.revision, id: "rev_human", author: "human" } };
  driver.requests.save.shift()!.resolve(saved);
  await driver.tick();
  const blobs: Blob[] = [];
  const originalUrl = URL.createObjectURL;
  const originalDocument = (globalThis as any).document;
  try {
    URL.createObjectURL = (blob: Blob | MediaSource) => {
      assert.ok(blob instanceof Blob); blobs.push(blob); return "blob:fixture";
    };
    (globalThis as any).document = { createElement: () => ({ click() {} }) };
    (window as any).setTimeout = () => 0;
    driver.find((node: any) => node.type === "button" && node.props?.children === "导出 JSON").props.onClick();
    const exported = JSON.parse(await blobs[0].text());
    assert.equal(exported.source.type, "imported");
    assert.equal(exported.source.imported_source.import_revision_id, imported.revision.id);
    assert.equal(exported.source.imported_source.v0_json, rawFile);
    assert.equal(exported.revision.author, "human");
  } finally {
    URL.createObjectURL = originalUrl;
    (globalThis as any).document = originalDocument;
  }
});

test("V0 file selection rejects a BOM and invalid UTF8 before import submission", async () => {
  for (const bytes of [new Uint8Array([0xef, 0xbb, 0xbf, 0x7b, 0x7d]),
                        new Uint8Array([0x7b, 0x22, 0x78, 0x22, 0x3a, 0x22, 0xff, 0x22, 0x7d])]) {
    const driver = buildDriver(); driver.draw();
    const original = "拒绝时保留的人工稿";
    driver.find((node: any) => node.props?.id === "draft-natural-zh").props.onChange({ target: { value: original } });
    driver.draw();
    driver.id("v0-import").props.onChange({ target: { files: [new File([bytes], "bad.json")], value: "" } });
    await driver.tick();
    assert.equal(driver.requests.imports.length, 0);
    assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, original);
    assert.match(driver.text(driver.find((node: any) => node.props?.role === "alert")), /PACKAGE_INVALID/);
  }
});

test("manual domain and technical form reaches the real save/compile request without a model", async () => {
  const driver = buildDriver(); driver.draw();
  const edit = (id: string, value: string) => { driver.id(id).props.onChange({ target: { value } }); driver.draw(); };
  edit("spec-observation", "雨滴\n空旷道路");
  edit("spec-inference", "可能刚刚下雨");
  edit("spec-creative_intent", "保留空镜，不加入人物");
  edit("spec-unknowns", "地点未知");
  edit("technical-camera_motion", "固定机位意图");
  edit("technical-duration_seconds", "6");
  edit("technical-beats", "水面\n道路");
  driver.id("evidence-add").props.onClick(); driver.draw();
  edit("evidence-0-ref", "本人笔记"); edit("evidence-0-excerpt", "仅供本机使用");
  driver.id("lock-domains.observation").props.onChange({ target: { checked: true } }); driver.draw();
  driver.click("compile-run");
  const spec = (driver.compileBodies[0] as any[])[0];
  assert.deepEqual(spec.domains.observation, ["雨滴", "空旷道路"]);
  assert.deepEqual(spec.domains.inference, ["可能刚刚下雨"]);
  assert.deepEqual(spec.domains.creative_intent, ["保留空镜，不加入人物"]);
  assert.deepEqual(spec.domains.unknowns, ["地点未知"]);
  assert.equal(spec.domains.user_evidence[0].source_ref, "本人笔记");
  assert.equal(spec.domains.user_evidence[0].verification, "user_supplied");
  assert.equal(spec.technical.duration_seconds, 6);
  assert.deepEqual(spec.technical.beats, ["水面", "道路"]);
  assert.deepEqual(spec.locked_fields, ["domains.observation"]);
  edit("technical-duration_seconds", "");
  edit("technical-camera_motion", "编译在途的新意图");
  driver.requests.compiles.shift()!.resolve({ text: "过期结果", warnings: [], template_version: "old" });
  await driver.tick();
  assert.equal(driver.id("compiled-result"), undefined);
  driver.click("document-save");
  assert.equal((driver.saves[0] as any).spec.technical.camera_motion, "编译在途的新意图");
  assert.equal((driver.saves[0] as any).spec.technical.duration_seconds, null);
  assert.deepEqual((driver.saves[0] as any).spec.domains, spec.domains);
  assert.equal((driver.saves[0] as any).source.kind, "manual");
  assert.equal(driver.requests.jobs.length + driver.requests.previews.length, 0);
});

test("Comfy adoption honours locked form fields and does not rewrite its machine source", async () => {
  const driver = buildDriver(); driver.draw();
  driver.id("spec-observation").props.onChange({ target: { value: "人工核对的空镜" } }); driver.draw();
  driver.id("lock-domains.observation").props.onChange({ target: { checked: true } }); driver.draw();
  const source = sourceReply(); const original = JSON.stringify(source);
  const pending = driver.find((node: any) => typeof node.props?.onAdopt === "function").props.onAdopt({}, "prv_one"); driver.draw();
  driver.requests.source.shift()!.resolve(source); await pending; await driver.tick();
  assert.equal(driver.id("spec-observation").props.value, "人工核对的空镜");
  assert.match(driver.text(driver.id("adoption-note")), /保留了锁定字段的人工值：观察/);
  assert.equal(JSON.stringify(source), original);
  driver.click("document-save");
  assert.deepEqual((driver.saves[0] as any).spec.domains.observation, ["人工核对的空镜"]);
  assert.equal((driver.saves[0] as any).source.model_run_id, "prv_one");
});

test("a newer structured edit protects the draft against a delayed Comfy adoption", async () => {
  const driver = buildDriver(); driver.draw();
  const pending = driver.find((node: any) => typeof node.props?.onAdopt === "function").props.onAdopt({}, "prv_one"); driver.draw();
  driver.id("spec-creative_intent").props.onChange({ target: { value: "在途新增的情节意图" } }); driver.draw();
  driver.requests.source.shift()!.resolve(sourceReply()); await pending; await driver.tick();
  assert.equal(driver.id("spec-creative_intent").props.value, "在途新增的情节意图");
  assert.match(driver.text(driver.id("document-state")), /冲突/);
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "");
});

test("invalid evidence IDs block actual save, compile and JSON handlers without losing the draft", async () => {
  for (const invalid of ["", "a".repeat(129)]) {
    const driver = buildDriver(); driver.draw();
    driver.id("evidence-add").props.onClick(); driver.draw();
    driver.id("evidence-0-excerpt").props.onChange({ target: { value: "编号错误仍需保留的依据正文" } }); driver.draw();
    driver.id("evidence-0-id").props.onChange({ target: { value: invalid } }); driver.draw();
    assert.equal(driver.id("evidence-0-id").props["aria-invalid"], true);
    driver.click("document-save");
    driver.click("compile-run");
    driver.find((node: any) => node.type === "button" && node.props?.children === "导出 JSON").props.onClick(); driver.draw();
    assert.equal(driver.requests.save.length, 0);
    assert.equal(driver.requests.compiles.length, 0);
    assert.match(driver.text(driver.id("manual-spec-error")), /第1条用户依据的编号需要1–128/);
    assert.equal(driver.id("evidence-0-excerpt").props.value, "编号错误仍需保留的依据正文");
    assert.equal(driver.id("evidence-0-id").props.value, invalid);
    const blobs: Blob[] = [];
    const originalUrl = URL.createObjectURL;
    const originalDocument = (globalThis as any).document;
    try {
      URL.createObjectURL = (blob: Blob | MediaSource) => { assert.ok(blob instanceof Blob); blobs.push(blob); return "blob:fixture"; };
      (globalThis as any).document = { createElement: () => ({ click() {} }) };
      (window as any).setTimeout = () => 0;
      driver.find((node: any) => node.type === "button" && node.props?.children === "导出 JSON").props.onClick();
      assert.equal(blobs.length, 0, "invalid structured JSON is not downloaded");
      driver.find((node: any) => node.type === "button" && node.props?.children === "导出 TXT").props.onClick();
      assert.equal(blobs.length, 1, "plain-text recovery export remains available");
      driver.id("evidence-0-id").props.onChange({ target: { value: "🌧".repeat(128) } }); driver.draw();
      assert.equal(driver.id("manual-spec-error"), undefined);
      driver.find((node: any) => node.type === "button" && node.props?.children === "导出 JSON").props.onClick();
      const output = JSON.parse(await blobs[1].text());
      assert.equal(output.prompt_spec.domains.user_evidence[0].id, "🌧".repeat(128));
      driver.click("compile-run");
      assert.equal(driver.requests.compiles.length, 1, "canonical exact-boundary ID compiles");
      driver.click("document-save");
      assert.equal(driver.requests.save.length, 1, "canonical exact-boundary ID saves");
    } finally { URL.createObjectURL = originalUrl; (globalThis as any).document = originalDocument; }
  }
});

test("adoption feedback names the retained fields and clears when switching to a new document", async () => {
  const driver = buildDriver(); driver.draw();
  for (const key of ["domains.observation", "technical.camera_motion"]) {
    driver.id("lock-" + key).props.onChange({ target: { checked: true } }); driver.draw();
  }
  const pending = driver.find((node: any) => typeof node.props?.onAdopt === "function").props.onAdopt({}, "prv_one"); driver.draw();
  driver.requests.source.shift()!.resolve(sourceReply()); await pending; await driver.tick();
  assert.match(driver.text(driver.id("adoption-note")), /观察、镜头变化/);
  driver.click("document-new");
  assert.equal(driver.id("adoption-note"), undefined);
});

test("a settled preview with admission still held disables adoption until the guard reopens", async () => {
  const driver = buildDriver(); driver.draw();
  const preview = () => driver.find((node: any) => typeof node.props?.onAdopt === "function");
  preview().props.onStateChange({ busy: false, locked: true }); driver.draw();
  assert.equal(preview().props.disabled, true, "the actual child adoption button uses this disabled prop");
  await preview().props.onAdopt({}, "prv_one");
  assert.equal(driver.requests.source.length, 0, "guard also refuses the stale admission");
  preview().props.onStateChange({ busy: false, locked: false }); driver.draw();
  assert.equal(preview().props.disabled, false);
  const pending = preview().props.onAdopt({}, "prv_one"); driver.draw();
  assert.equal(driver.requests.source.length, 1);
  driver.requests.source.shift()!.resolve(sourceReply()); await pending; await driver.tick();
  assert.equal(driver.find((node: any) => node.props?.id === "draft-natural-zh").props.value, "原始模型描述");
});

for (const field of ["document-title", "compile-mode"]) {
  test(`same-document ${field} edits clear prior adoption feedback`, async () => {
    const driver = buildDriver(); driver.draw();
    driver.id("lock-mode").props.onChange({ target: { checked: true } }); driver.draw();
    const pending = driver.find((node: any) => typeof node.props?.onAdopt === "function").props.onAdopt({}, "prv_one"); driver.draw();
    driver.requests.source.shift()!.resolve(sourceReply()); await pending; await driver.tick();
    assert.match(driver.text(driver.id("adoption-note")), /表达模式/);
    driver.id(field).props.onChange({ target: { value: field === "compile-mode" ? "cinematic" : "人工新标题" } }); driver.draw();
    assert.equal(driver.id("adoption-note"), undefined);
  });
}
