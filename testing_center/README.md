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
