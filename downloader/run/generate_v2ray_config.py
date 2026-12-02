#!/usr/bin/env python3
"""Generate V2Ray config.json with N Tor SOCKS5 outbounds for circuit balancing."""

import argparse
import json
import os
import sys
from pathlib import Path


def parse_torservnum(raw_value: str | None) -> int:
    """Validate TORSERVNUM is an integer in the range 1..254."""
    if raw_value is None or raw_value == "":
        raise ValueError(
            "TORSERVNUM must be set to an integer between 1 and 254 (e.g., 50)."
        )
    try:
        count = int(raw_value)
    except ValueError as exc:
        raise ValueError(
            f"Invalid TORSERVNUM '{raw_value}': must be an integer between 1 and 254."
        ) from exc

    if isinstance(raw_value, str) and raw_value.strip() != str(count):
        raise ValueError(
            f"Invalid TORSERVNUM '{raw_value}': must be an integer between 1 and 254."
        )

    if not 1 <= count <= 254:
        raise ValueError(
            f"TORSERVNUM={count} is out of range: must be between 1 and 254 "
            "(127.0.0.1..127.0.0.254)."
        )
    return count


def build_v2ray_config(tor_server_count: int) -> dict:
    """Build the V2Ray configuration dictionary."""
    if not 1 <= tor_server_count <= 254:
        raise ValueError("tor_server_count must be between 1 and 254")

    outbounds = [
        {
            "protocol": "socks",
            "sendThrough": f"127.0.0.{idx}",
            "tag": f"tor-{idx}",
            "settings": {
                "servers": [
                    {
                        "address": "127.0.0.1",
                        "port": 9050,
                    }
                ]
            },
        }
        for idx in range(1, tor_server_count + 1)
    ]

    return {
        "log": {
            "access": "/log/v2ray_access.log",
            "error": "/log/v2ray_error.log",
            "loglevel": "debug",
        },
        "inbounds": [
            {
                "port": 16001,
                "listen": "127.0.0.1",
                "protocol": "http",
                "sniffing": {
                    "enabled": True,
                    "destOverride": ["http", "tls"],
                },
            }
        ],
        "outbounds": outbounds,
        "routing": {
            "rules": [
                {
                    "type": "field",
                    "network": "tcp",
                    "balancerTag": "balancer",
                }
            ],
            "balancers": [
                {
                    "tag": "balancer",
                    "selector": ["tor-"],
                    "strategy": {"type": "random"},
                }
            ],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate V2Ray config.json")
    parser.add_argument(
        "--torservnum",
        default=os.environ.get("TORSERVNUM", "50"),
        help="Number of Tor outbound circuits (1..254). Defaults to TORSERVNUM env or 50.",
    )
    parser.add_argument(
        "--output",
        default="/conf/config.json",
        help="Output path for V2Ray config.json (default: /conf/config.json).",
    )
    args = parser.parse_args(argv)

    try:
        count = parse_torservnum(args.torservnum)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    config = build_v2ray_config(count)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
