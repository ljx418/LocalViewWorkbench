import assert from "node:assert/strict";
import test from "node:test";
import { controlOllama, getEnginePreviewBounded, getReadiness, startAnalysis } from "./api";

test("readiness uses the public same-origin endpoint", async () => {
  const original = globalThis.fetch;
  let requested = "";
  globalThis.fetch = (async (input: string | URL | Request) => {
    requested = String(input);
    return new Response(JSON.stringify({
      data: { ready: false, model: "gemma4:26b", reason: "OLLAMA_UNAVAILABLE" },
      request_id: "test", schema_version: "lvw.api/1",
    }), { status: 200, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  try {
    const readiness = await getReadiness();
    assert.equal(requested, "/api/v1/readiness");
    assert.deepEqual(readiness, {
      ready: false, model: "gemma4:26b", reason: "OLLAMA_UNAVAILABLE"});
  } finally {
    globalThis.fetch = original;
  }
});

test("runtime controls use only fixed actions and the local control header", async () => {
  const original = globalThis.fetch;
  let requested = ""; let init: RequestInit | undefined;
  globalThis.fetch = (async (input: string | URL | Request, options?: RequestInit) => {
    requested = String(input); init = options;
    return new Response(JSON.stringify({ data: { protocol: "lvw.runtime/1", lvw: { state: "ready" },
      ollama: { state: "stopped", reachable: false, model: "gemma4:26b",
        model_ready: false, model_loaded: false, managed: false, pid: null,
        reason: "OLLAMA_UNAVAILABLE", last_error: null },
      actions: { can_start: true, can_reset: false, can_stop: false } },
      request_id: "test", schema_version: "lvw.api/1" }),
      { status: 200, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  try {
    await controlOllama("start");
    assert.equal(requested, "/api/v1/runtime/ollama/start");
    assert.equal(init?.method, "POST");
    assert.deepEqual(init?.headers, { "X-LVW-Control": "local-ui" });
  } finally { globalThis.fetch = original; }
});

test("analysis sends visual mode, bounded content profile, and custom guidance", async () => {
  const original = globalThis.fetch;
  let body = "";
  globalThis.fetch = (async (_input: string | URL | Request, options?: RequestInit) => {
    body = String(options?.body);
    return new Response(JSON.stringify({ data: { id: "job_1", status: "queued",
      resource_state: "unknown", result_ref: null, error_code: null },
      request_id: "test", schema_version: "lvw.api/1" }),
      { status: 202, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  try {
    await startAnalysis("med_1", "cinematic", "adult-art", "保留皮肤纹理");
    const payload = JSON.parse(body);
    assert.equal(payload.mode, "cinematic");
    assert.equal(payload.content_profile, "adult-art");
    assert.equal(payload.custom_guidance, "保留皮肤纹理");
  } finally { globalThis.fetch = original; }
});

test("a stalled preview read is aborted and an owner can cancel it", async () => {
  const original = globalThis.fetch;
  const requestedSignals: AbortSignal[] = [];
  globalThis.fetch = (async (_input: string | URL | Request, options?: RequestInit) => {
    const signal = options?.signal as AbortSignal;
    requestedSignals.push(signal);
    return await new Promise<Response>((_resolve, reject) => {
      signal.addEventListener("abort", () => reject(signal.reason), { once: true });
    });
  }) as typeof fetch;
  try {
    await assert.rejects(getEnginePreviewBounded("prv_timeout", undefined, 10),
      (error: unknown) => error instanceof DOMException && error.name === "TimeoutError");
    assert.equal(requestedSignals.length, 1);
    assert.equal(requestedSignals[0].aborted, true);

    const owner = new AbortController();
    const pending = getEnginePreviewBounded("prv_owner_cancel", owner.signal, 1000);
    owner.abort(new DOMException("request replaced", "AbortError"));
    await assert.rejects(pending,
      (error: unknown) => error instanceof DOMException && error.name === "AbortError");
    assert.equal(requestedSignals.length, 2);
    assert.equal(requestedSignals[1].aborted, true);
  } finally {
    globalThis.fetch = original;
  }
});
