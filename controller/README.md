# Controller (AriaNg + Nginx)

The controller image bundles **AriaNg `1.3.15`** (standard release zip, including all local font assets) verified by SHA-256 during `docker build`.

- Upstream release: https://github.com/mayswind/AriaNg/releases/download/1.3.15/AriaNg-1.3.15.zip
- Pinned SHA-256: `d2317e441966ad31f1e342cb6a6cc1c51808fb0a10cf6e39cb30b0517b3e7823`

## Updating AriaNg

1. Update `ARIANG_VERSION` and `ARIANG_SHA256` in [`controller/dockerfile`](dockerfile).
2. Rebuild the controller image: `docker compose build controller`.

## Security Note (Upstream EOL Dependencies)

AriaNg `1.3.x` bundles legacy upstream dependencies (AngularJS `1.6.10` and jQuery `3.4.1`) that are end-of-life. Keep the controller bound to `127.0.0.1:8080` (do not expose it directly to untrusted networks); [`controller/conf/nginx.conf`](conf/nginx.conf) enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and a `Content-Security-Policy` header as defense-in-depth.
