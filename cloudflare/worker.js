const ALLOWED_SYMBOLS = new Set([
  "XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY",
  "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"
]);

function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff"
    }
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method !== "GET") {
      return json({ status: "method_not_allowed", message: "Use GET." }, 405);
    }

    if (url.pathname === "/" || url.pathname === "/health") {
      return json({
        status: "worker_online",
        service: "MITS Naif market-data proxy",
        market_endpoint: "/api/market"
      });
    }

    if (url.pathname !== "/api/market") {
      return json({ status: "not_found", message: "Route not found." }, 404);
    }

    const key = env && env.NAIF_KEY;
    if (!key || typeof key !== "string") {
      return json({
        status: "not_configured",
        provider: "naif",
        message: "NAIF_KEY is not configured as a Worker secret."
      }, 503);
    }

    const requested = (url.searchParams.get("symbols") ||
      "XAUUSD,XAGUSD,EURUSD,GBPUSD,USDJPY")
      .split(",")
      .map(value => value.trim().toUpperCase())
      .filter(Boolean);

    const symbols = [...new Set(requested)];
    if (
      symbols.length === 0 ||
      symbols.length > 9 ||
      symbols.some(symbol => !ALLOWED_SYMBOLS.has(symbol))
    ) {
      return json({
        status: "invalid_request",
        message: "Unsupported symbol list. Maximum 9 allowed symbols."
      }, 400);
    }

    try {
      const upstream = await fetch(
        "https://api.naif.ae/api/v1/rates?symbols=" +
          encodeURIComponent(symbols.join(",")),
        {
          method: "GET",
          headers: {
            "Authorization": "Bearer " + key,
            "Accept": "application/json"
          },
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
          message: typeof payload.detail === "string"
            ? payload.detail
            : "Market data provider rejected the request.",
          request_id: requestId,
          retry_after: upstream.headers.get("Retry-After")
        }, upstream.status === 429 ? 429 : 502);
      }

      const payload = await upstream.json();
      if (!Array.isArray(payload.items)) {
        return json({
          status: "invalid_provider_response",
          message: "Provider response did not contain a valid items array."
        }, 502);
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
        refresh_seconds: Number.isFinite(payload.refresh_seconds)
          ? payload.refresh_seconds
          : 60,
        items,
        attribution: payload.attribution || null,
        quota_remaining: remaining ? Number(remaining) : null
      });
    } catch (error) {
      return json({
        status: "unavailable",
        provider: "naif",
        message: error && error.name === "TimeoutError"
          ? "Market data request timed out."
          : "Market data provider is temporarily unreachable."
      }, 504);
    }
  }
};
