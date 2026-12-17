import { test } from "node:test";
import assert from "node:assert/strict";
import router from "./game-router.mjs";

const env = { GAMES: JSON.stringify({
  "golden-key": "salkeld-golden-key.pages.dev",
  racer: "racer.pages.dev",
}) };

test("routes games and nested assets, preserving query strings", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, init) => {
    calls.push([url.href, init.method]);
    return new Response(null, { status: 200 });
  });
  for (const [path, method] of [
    ["/golden-key?map=2", "GET"],
    ["/golden-key/", "HEAD"],
    ["/racer/images/car.png?v=2", "GET"],
    ["/racer//example.org/test", "GET"],
  ]) {
    const response = await router.fetch(new Request("https://game.salkeld.net" + path, { method }), env);
    assert.equal(response.status, 200);
  }
  assert.deepEqual(calls, [
    ["https://salkeld-golden-key.pages.dev/?map=2", "GET"],
    ["https://salkeld-golden-key.pages.dev/", "HEAD"],
    ["https://racer.pages.dev/images/car.png?v=2", "GET"],
    ["https://racer.pages.dev//example.org/test", "GET"],
  ]);
});

test("unknown games and writes never reach an origin", async (t) => {
  t.mock.method(globalThis, "fetch", () => assert.fail("unexpected fetch"));
  for (const path of ["/", "/golden-keyboard", "/constructor", "/__proto__"]) {
    assert.equal((await router.fetch(new Request("https://game.salkeld.net" + path), env)).status, 404);
  }
  assert.equal((await router.fetch(new Request("https://game.salkeld.net/golden-key", {method:"POST"}), env)).status, 405);
});
