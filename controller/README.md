# Controller (AriaNg + Nginx)

The controller image fetches **AriaNg `1.3.15`** (standard release zip including `fonts/` and its MIT `LICENSE`) and verifies its SHA-256 checksum during `docker build`.

- Upstream release: https://github.com/mayswind/AriaNg/releases/download/1.3.15/AriaNg-1.3.15.zip
- Pinned SHA-256: `d2317e441966ad31f1e342cb6a6cc1c51808fb0a10cf6e39cb30b0517b3e7823`

## Updating AriaNg

1. Update `ARIANG_VERSION` and `ARIANG_SHA256` in [`controller/dockerfile`](dockerfile).
2. Rebuild the controller image: `docker compose build controller`.

## Security Note

AriaNg `1.3.x` bundles end-of-life upstream JS libraries (AngularJS `1.6.10` and jQuery `3.3.1`). Keep port `8080` bound to `127.0.0.1` and do not expose it directly to untrusted networks. [`controller/conf/nginx.conf`](conf/nginx.conf) adds `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Content-Security-Policy` headers as defense-in-depth.
