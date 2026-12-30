import test from "node:test";
import assert from "node:assert/strict";
import { onRequestGet } from "../functions/api/market.js";

const request = (query = "") => new Request("https://preview.example/api/market" + query);

test("fails closed when provider secret is absent", async () => {
  const response = await onRequestGet({ request: request(), env: {} });
  assert.equal(response.status, 503);
  assert.equal((await response.json()).status, "not_configured");
});

test("rejects unsupported symbols before calling provider", async () => {
  const response = await onRequestGet({
    request: request("?symbols=XAUUSD,NOTREAL"),
    env: { NAIF_KEY: "test-secret" }
  });
  assert.equal(response.status, 400);
});

test("normalizes provider prices and never returns the API key", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (_url, options) => {
    assert.equal(options.headers.Authorization, "Bearer test-secret");
    return new Response(JSON.stringify({
      generated_at: "2026-12-30T06:00:00Z",
      refresh_seconds: 60,
      items: [{ code: "XAUUSD", name: "Gold ounce", category: "gold", currency: "USD",
        unit: "per ounce", buy: 4300.1, sell: 4301.2, updated_at: "2026-12-30T05:59:50Z", stale: false }],
      attribution: { text: "Prices from naif.ae", url: "https://naif.ae" }
    }), { status: 200, headers: { "X-RateLimit-Remaining": "1499" } });
  };
  try {
    const response = await onRequestGet({
      request: request("?symbols=XAUUSD"),
      env: { NAIF_KEY: "test-secret" }
    });
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.items[0].buy, 4300.1);
    assert.equal(body.items[0].sell, 4301.2);
    assert.equal(JSON.stringify(body).includes("test-secret"), false);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
