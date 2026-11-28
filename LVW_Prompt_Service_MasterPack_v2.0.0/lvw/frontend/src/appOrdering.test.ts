import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import test from "node:test";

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

function buildDriver() {
  const state: unknown[] = [];
  const effects: Array<() => void> = [];
  const intervals = new Map<number, { fn: () => void; ms: number }>();
  const requests: Record<string, Deferred[]> = {
    locations: [], comfy: [], runtime: [], apply: [], cleanup: [], readiness: [], upload: [], jobs: [],
  };
  let cursor = 0;
  let intervalId = 0;
  let tree: unknown;

  const defer = (kind: string) => new Promise<unknown>((resolve, reject) => {
    requests[kind].push({ resolve, reject } as Deferred);
  });
  const mocks = {
    getEngineLocations: () => defer("locations"),
    getEnginePreviewStatus: () => defer("comfy"),
    getRuntimeStatus: () => defer("runtime"),
    applyEngineConnection: () => defer("apply"),
    cleanupResources: () => defer("cleanup"),
    getReadiness: () => defer("readiness"),
    uploadMedia: () => defer("upload"),
    startAnalysis: () => defer("jobs"),
    cancelJob: () => { throw new Error("an accepted job must not be cancelled by a metadata failure"); },
  };
  const hooks = {
    useState(initial: unknown) {
      const index = cursor++;
      if (!(index in state)) state[index] = initial;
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
  };
  const Preview = function Preview() { return null; };
  const cache = new Map<string, unknown>();
  const load = (name: string): unknown => {
    if (name === "react") return hooks;
    if (name === "react/jsx-runtime") return React;
    if (name === "./api") return mocks;
    if (name === "./EnginePreview") return { EnginePreview: Preview };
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

  return { requests, draw, tick, id, text, click, select, reset, poll, find };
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
  driver.select("ollama");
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
  driver.select("ollama");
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
  driver.select("ollama");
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
  driver.select("ollama");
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
