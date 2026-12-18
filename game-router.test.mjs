import { test } from "node:test";
import assert from "node:assert/strict";
import router from "./game-router.mjs";

const env = { GAMES: JSON.stringify({
  "golden-key": "salkeld-golden-key.pages.dev",
  minigolf: "salkeld-minigolf.pages.dev",
  carpark: "salkeld-carpark.pages.dev",
}) };

test("routes games and nested assets, preserving query strings", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, init) => {
    calls.push([url.href, init.method]);
    return new Response(null, { status: 200 });
  });
  for (const [path, method] of [
    ["/minigolf?course=12&holes=18", "GET"],
    ["/minigolf/", "HEAD"],
    ["/golden-key?map=2", "GET"],
    ["/golden-key/", "HEAD"],
    ["/carpark/images/car.png?v=2", "GET"],
    ["/carpark//example.org/test", "GET"],
  ]) {
    const response = await router.fetch(new Request("https://game.salkeld.net" + path, { method }), env);
    assert.equal(response.status, 200);
  }
  assert.deepEqual(calls, [
    ["https://salkeld-minigolf.pages.dev/?course=12&holes=18", "GET"],
    ["https://salkeld-minigolf.pages.dev/", "HEAD"],
    ["https://salkeld-golden-key.pages.dev/?map=2", "GET"],
    ["https://salkeld-golden-key.pages.dev/", "HEAD"],
    ["https://salkeld-carpark.pages.dev/images/car.png?v=2", "GET"],
    ["https://salkeld-carpark.pages.dev//example.org/test", "GET"],
  ]);
});

test("unknown games and writes never reach an origin", async (t) => {
  t.mock.method(globalThis, "fetch", () => assert.fail("unexpected fetch"));
  for (const path of ["/", "/golden-keyboard", "/constructor", "/__proto__"]) {
    assert.equal((await router.fetch(new Request("https://game.salkeld.net" + path), env)).status, 404);
  }
  assert.equal((await router.fetch(new Request("https://game.salkeld.net/golden-key", {method:"POST"}), env)).status, 405);
});

test("Carpark redirects to a directory so both scripts stay under its prefix", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url) => {
    calls.push(url.href);
    return new Response(null);
  });
  const entry = "https://game.salkeld.net/carpark?shift=1";
  for (const method of ["GET", "HEAD"]) {
    const res = await router.fetch(new Request(entry, { method }), env);
    assert.equal(res.status, 308);
    assert.equal(res.headers.get("Location"), "https://game.salkeld.net/carpark/?shift=1");
  }
  const base = "https://game.salkeld.net/carpark/?shift=1";
  for (const path of ["", "engine.js", "game.js"]) {
    await router.fetch(new Request(new URL(path, base)), env);
  }
  assert.deepEqual(calls, [
    "https://salkeld-carpark.pages.dev/?shift=1",
    "https://salkeld-carpark.pages.dev/engine.js",
    "https://salkeld-carpark.pages.dev/game.js",
  ]);
});
