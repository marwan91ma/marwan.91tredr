const ALLOWED_SYMBOLS = new Set([
  "XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY",
  "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"
]);

function json(body, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      ...extraHeaders
    }
  });
}

export async function onRequestGet({ request, env }) {
  const url = new URL(request.url);
  if (url.pathname !== "/api/market") return json({ error: "Not found" }, 404);

  const key = env.NAIF_KEY;
  if (!key) {
    return json({
      status: "not_configured",
      provider: "naif",
      message: "NAIF_KEY is not configured in Cloudflare Pages environment variables."
    }, 503);
  }

  const requested = (url.searchParams.get("symbols") || "XAUUSD,EURUSD,GBPUSD,USDJPY,USDCHF,USDCAD,AUDUSD")
    .split(",").map(s => s.trim().toUpperCase()).filter(Boolean);
  const symbols = [...new Set(requested)];
  if (!symbols.length || symbols.length > 9 || symbols.some(s => !ALLOWED_SYMBOLS.has(s))) {
    return json({ status: "invalid_request", message: "Unsupported symbol list." }, 400);
  }

  try {
    const upstream = await fetch(
      "https://api.naif.ae/api/v1/rates?symbols=" + encodeURIComponent(symbols.join(",")),
      {
        method: "GET",
        headers: { "Authorization": "Bearer " + key, "Accept": "application/json" },
        signal: AbortSignal.timeout(10000)
      }
    );
    const requestId = upstream.headers.get("X-Request-ID");
    const remaining = upstream.headers.get("X-RateLimit-Remaining");
    if (!upstream.ok) {
      const payload = await upstream.json().catch(() => ({}));
      return json({
        status: "provider_error",
        provider: "naif",
        upstream_status: upstream.status,
        message: typeof payload.detail === "string" ? payload.detail : "Market data provider rejected the request.",
        request_id: requestId,
        retry_after: upstream.headers.get("Retry-After")
      }, upstream.status === 429 ? 429 : 502);
    }

    const payload = await upstream.json();
    if (!Array.isArray(payload.items)) {
      return json({ status: "invalid_provider_response", message: "Provider response did not contain a valid items array." }, 502);
    }

    const items = payload.items.map(item => ({
      code: String(item.code || ""),
      name: String(item.name || item.code || ""),
      category: String(item.category || ""),
      currency: String(item.currency || ""),
      unit: item.unit ?? null,
      buy: Number.isFinite(item.buy) ? item.buy : null,
      sell: Number.isFinite(item.sell) ? item.sell : null,
      updated_at: item.updated_at || null,
      stale: item.stale === true
    }));

    return json({
      status: "ok",
      provider: "naif",
      generated_at: payload.generated_at || null,
      refresh_seconds: Number.isFinite(payload.refresh_seconds) ? payload.refresh_seconds : 60,
      items,
      attribution: payload.attribution || null,
      quota_remaining: remaining ? Number(remaining) : null
    });
  } catch (error) {
    return json({
      status: "unavailable",
      provider: "naif",
      message: error && error.name === "TimeoutError" ? "Market data request timed out." : "Market data provider is temporarily unreachable."
    }, 504);
  }
}
