# aria2-onion-downloader

## What is this for?
Ever tried to download multi-part, multi-GB files over the Tor onion network and had it take days? Look no further.

This repository provides a Docker Compose stack that runs an **AriaNg** web interface (`controller`) alongside a patched **aria2** downloader (`downloader`) routed through **V2Ray** and **Tor**:

```text
aria2c (split=10) ──► V2Ray HTTP inbound (127.0.0.1:16001)
                         │ random balancer
                         ▼
               Tor SOCKS5 outbounds (sendThrough 127.0.0.1..N -> 127.0.0.1:9050)
```

- `aria2c` splits each download into 10 connections by default and sends them to V2Ray (`127.0.0.1:16001`).
- V2Ray load-balances TCP connections randomly across `TORSERVNUM` (default `50`, range `1..254`) SOCKS5 outbounds with distinct `sendThrough` loopback addresses (`127.0.0.1`..`127.0.0.N`).
- Tor's `IsolateClientAddr` assigns separate circuits per source loopback address, allowing up to 10x throughput on a single download and even higher throughput across parallel downloads.
- `controller` runs Nginx to serve the AriaNg Web UI and reverse-proxy `/jsonrpc` (HTTP and WebSocket) to `downloader`.

![2021-04-12_Aria2](https://user-images.githubusercontent.com/1722036/114446811-f3760400-9bd1-11eb-9bef-7a17d077326b.PNG)

## Quick Start

1. Copy `.env.example` to `.env` and set a strong `RPCSECRET` (or leave it empty to auto-generate a random 32-character secret on startup):
   ```bash
   cp .env.example .env
   ```
2. Configure your VPN credentials in `docker-compose.yml` under `gluetun` (see [gluetun docs](https://github.com/qdm12/gluetun)).
3. Start the stack:
   ```bash
   docker compose up -d
   ```
   This starts 3 containers:
   - `gluetun`: VPN gateway. Ports `127.0.0.1:6800` (aria2 RPC) and `127.0.0.1:8080` (AriaNg Web UI) are published on `gluetun` because `downloader` and `controller` use `network_mode: "service:gluetun"` to enforce the VPN kill-switch.
   - `downloader`: `tor` + `v2ray` + patched `aria2c`.
   - `controller`: Nginx serving AriaNg on `http://localhost:8080` and proxying `/jsonrpc`.

4. Open `http://localhost:8080` in your browser, go to **AriaNg Settings -> RPC**, and set **Aria2 RPC Secret Token** to your `RPCSECRET`.
   - You can connect via the same-origin reverse proxy (`http://localhost:8080/jsonrpc`) or directly to `127.0.0.1:6800/jsonrpc`.
   - After adding downloads, give Tor circuits a few seconds to establish.

Your downloaded files are saved to `./downloader/data/`.

## Configuration

### Environment Variables (`downloader`)

| Variable | Default | Range / Values | Description |
|---|---|---|---|
| `RPCPORT` | `6800` | `1..65535` | aria2 JSON-RPC listen port. |
| `RPCSECRET` | *(empty — auto-generated)* | Non-empty string (not `TEST123`) | aria2 RPC secret token. If unset/empty, a random 32-char hex secret is generated and printed at startup. `TEST123` is rejected. |
| `TORSERVNUM` | `50` | `1..254` | Number of V2Ray `tor-*` outbounds (`127.0.0.1`..`127.0.0.N`). Capped at `254` to keep valid IPv4 loopback addresses. |
| `GETTORUA` | `false` (`true` in compose) | `true` / `false` | Fetches the latest Tor Browser User-Agent on startup and updates `downloader/conf/aria2.conf`. |
| `TOR_BOOTSTRAP_TIMEOUT` | `180` | Positive integer (seconds) | Maximum time to wait for Tor to bootstrap on port `9050` before exiting with an error. |

### Runtime-Generated & Modified Files

- `downloader/conf/config.json`: Regenerated on every container startup by `downloader/run/generate_v2ray_config.py` from `TORSERVNUM`.
- `downloader/conf/torrc`: Generated on startup by `creatorrc.py --speetor` (falls back to default `tor` config if generation fails).
- `downloader/conf/aria2.conf`: `user-agent=` is updated in place when `GETTORUA=true`.
- `downloader/conf/aria2.session`: Created/updated by `aria2c` to persist active/paused downloads.

## Why Three Containers?

Keeping `controller` separate from `downloader` allows you to run multiple `downloader` instances (with different RPC ports/configs) and manage all of them from a single AriaNg Web UI by adding multiple RPC endpoints in AriaNg Settings.

## Without VPN

If you do not want to route traffic through a VPN, use `docker-compose_no_vpn.yml`:

```bash
docker compose -f docker-compose_no_vpn.yml up -d
```

## Bulk Download

Place `.txt` files containing URLs in `downloader/conf/`. They are read **only on container startup** via `aria2c -i`. If multiple `.txt` files exist, they are concatenated into `downloader/conf/aria2_input_from_conf.txt`.

## Security Posture

- **Localhost-only bindings:** Ports `6800` and `8080` bind to `127.0.0.1` only. Do not expose them directly to the internet.
- **RPC secret enforcement:** `run_aria2.sh` rejects the legacy `TEST123` placeholder and generates a random secret if `RPCSECRET` is unset.
- **AriaNg upstream advisory:** AriaNg `1.3.15` bundles end-of-life upstream JavaScript libraries (AngularJS `1.6.10` and jQuery `3.4.1`). Nginx adds `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer` headers as defense-in-depth.

## Credits
- This Dockerfile helped in the creation of this solution: https://github.com/abcminiuser/docker-aria2-with-webui
- [@unconfigured](https://github.com/unconfigured) for the load-balancing idea
- [@reece394](https://github.com/reece394) for many great additions
