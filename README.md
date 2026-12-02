
# aria2-onion-downloader
## What is this for?
Ever tried to download, for example, leaks from the onion network which have multiple parts with multiple GBs for each file and it took days? Look no further and behold ;)

This repo contains a `docker-compose.yml` file which will spawn an AriaNg web interface (`controller`) as well as a `downloader` (`tor` + `v2ray` + patched `aria2c`). V2Ray load-balances connections across `TORSERVNUM` (default `50`, range `1..254`) SOCKS5 outbounds with distinct `127.0.0.N` `sendThrough` addresses, so Tor's `IsolateClientAddr` gives each outbound its own circuit, while Nginx serves the AriaNg web UI. This means you can download at a really high speed, since Aria2 fragments downloads by default to 10 connections across those Tor circuits — reaching up to 10x the speed in a single download and even higher speeds when you download multiple parts in parallel!

![2021-04-12_Aria2](https://user-images.githubusercontent.com/1722036/114446811-f3760400-9bd1-11eb-9bef-7a17d077326b.PNG)

## Usage
First, always change `RPCSECRET` in `docker-compose.yml` and enter your VPN details under `gluetun`.

Afterwards you can run `docker compose up`, which will start 3 containers: a `controller`, a `downloader`, and the `gluetun` VPN gateway. Ports `6800` (RPC) and `8080` (Web UI) are published on `gluetun` (bound to `127.0.0.1`) because `downloader` and `controller` use `network_mode: "service:gluetun"` to keep all traffic inside the VPN tunnel. It is not recommended to expose these ports to the internet.

When you open the Web UI via `http://localhost:8080`, you should first navigate to `AriaNg Settings`, click on the `RPC` tab, and adjust `RPCSECRET` to match the one in `docker-compose.yml`. Afterwards you can add downloads. If the downloads don't start at once, please give Tor a few seconds to establish circuits :)

Your downloads will be in `./downloader/data/`.

## Configuration
Environment variables for `downloader`:

| Variable | Default | Description |
|---|---|---|
| `RPCPORT` | `6800` | aria2 JSON-RPC listen port (`1..65535`). |
| `RPCSECRET` | `TEST123` | aria2 RPC secret token (change this before starting). |
| `TORSERVNUM` | `50` | Number of V2Ray `tor-*` outbounds (`1..254`, bounded by `127.0.0.1..127.0.0.254`). |
| `GETTORUA` | `true` (in compose) | Fetches the latest Tor Browser User-Agent on startup and updates `aria2.conf`. |
| `TOR_BOOTSTRAP_TIMEOUT` | `180` | Seconds to wait for Tor to bootstrap on port `9050` before failing. |

Runtime-generated / modified files in `downloader/conf/`:
- `config.json`: regenerated on every container startup from `TORSERVNUM`.
- `torrc`: generated on startup by `creatorrc.py --speetor` (falls back to default Tor config on failure).
- `aria2.conf`: `user-agent=` is updated in place when `GETTORUA=true`.

## Why keep three containers
Yeah, the web UI could be easily integrated into the downloader instance. This way you would save some resources BUT in the layout it is right now, you could simply spawn multiple downloaders by copying the corresponding lines in `docker-compose.yml` and adding them as RPCs in AriaNg, resulting in even higher download rates.

## Without VPN
If you want your containers to NOT use a VPN, use `docker-compose_no_vpn.yml` instead of the default `docker-compose.yml`:
`docker compose -f docker-compose_no_vpn.yml up`

## Bulk Download
You can place `.txt` files containing links in `downloader/conf/`. These will be read _only_ on container startup and download the links in the text file.

## Credits
- This Dockerfile really helped me in the creation of this solution: https://github.com/abcminiuser/docker-aria2-with-webui
- [@unconfigured](https://github.com/unconfigured) for the load-balancing idea
- [@reece394](https://github.com/reece394) for many great additions
