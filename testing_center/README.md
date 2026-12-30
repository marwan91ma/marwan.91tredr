# MITS Testing Center — bootstrap

## Current scope
- `preview/index.html` is a responsive static preview shell.
- It is **not** the live Tkinter UI and does not connect to MT5.
- All values are placeholders. No secrets, broker credentials, or execution controls belong here.
- Trading remains disabled; do not add live-order capability to this preview.

## Cloud deployment
Recommended first step: Cloudflare Pages on its Free plan.
- Build output directory: `testing_center/preview`
- Do not designate a production branch for this project until explicitly approved.
- Connect the repository and use branch/PR preview deployments.
- Use the generated `*.pages.dev` URL; no custom domain is required.
- Keep the Cloudflare account private and enable access controls if the preview contains non-public information.

Preview URLs require connecting and configuring the Pages project. They are not active yet.

## Windows desktop caveat
GitHub-hosted Windows runners can execute automated checks and create artifacts, but they are not a persistent interactive desktop for remote browsing. A dedicated Windows VM is a separate cost and security decision.

## Next steps
1. Complete Python and Windows CI.
2. Add automated Tkinter screenshots and UI smoke tests.
3. Publish sanitized screenshots and test reports per commit.
4. Connect Cloudflare Pages and surface preview URLs in PR checks.
5. Consider a dedicated Windows VM only if hosted runners cannot meet interactive inspection needs.


## Live market data preview (Naif)

The preview now includes a server-side Pages Function at `/api/market`.
The function calls Naif's `/api/v1/rates` endpoint and never exposes the API key to browser JavaScript.

### Cloudflare Pages configuration
- Keep the Pages project connected to this repository.
- Set the project root directory to the repository root (not `testing_center/preview`) so the root `functions/` directory is detected.
- Keep the build command empty and set the build output directory to `testing_center/preview`.
- In Pages > Settings > Variables and Secrets, add an encrypted secret named `NAIF_KEY` for both Preview and Production environments as appropriate. Do not put the value in GitHub, HTML, query strings, or chat.
- Trigger a new deployment after adding the secret.

### Provider setup
- Create a Naif account and obtain the free API key: https://naif.ae/docs
- Register and verify the Pages hostname in the key's allowed domains/origins as required by Naif. The provider documents domain verification and requires attribution for free-plan prices.
- Free API data refreshes every 60 seconds, allows 1,500 requests/day, up to 20 symbols/request, and does not include SSE streaming. The preview polls one bundled request per minute.
- The UI must show the provider attribution beside prices and mark stale quotes. The free plan is suitable for a private evaluation preview; verify the provider's display and redistribution terms before exposing it to public users.

### Security and scope
- The function uses a fixed symbol allowlist, server-side Bearer authentication, timeout handling, and sanitized error responses.
- No order, broker, account, or trading execution endpoints are exposed. Live execution remains locked.
- Do not commit `NAIF_KEY`. Rotate it immediately if it is ever exposed.

### Verification
Run `npm run test:market` and `node --check functions/api/market.js`.
The tests mock the provider; they validate the proxy contract but do not prove a live provider connection. A real connection test requires the user's own Naif key configured as a Cloudflare secret.
