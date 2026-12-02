import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "downloader" / "run"))

import generate_v2ray_config


class TestGenerateV2RayConfig(unittest.TestCase):
    def test_valid_counts(self) -> None:
        for count in (1, 3, 50, 254):
            with self.subTest(count=count):
                parsed = generate_v2ray_config.parse_torservnum(str(count))
                self.assertEqual(parsed, count)

                cfg = generate_v2ray_config.build_v2ray_config(count)
                self.assertEqual(len(cfg["outbounds"]), count)
                self.assertEqual(cfg["outbounds"][0]["sendThrough"], "127.0.0.1")
                self.assertEqual(cfg["outbounds"][-1]["sendThrough"], f"127.0.0.{count}")
                self.assertEqual(cfg["outbounds"][0]["tag"], "tor-1")
                self.assertEqual(cfg["outbounds"][-1]["tag"], f"tor-{count}")
                self.assertNotIn("streamSettings", cfg["inbounds"][0])
                self.assertEqual(cfg["inbounds"][0]["protocol"], "http")

    def test_invalid_counts_rejected(self) -> None:
        for raw in ("0", "-1", "255", "999", "abc", "", None):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                generate_v2ray_config.parse_torservnum(raw)

    def test_cli_writes_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "config.json"
            rc = generate_v2ray_config.main(
                ["--torservnum", "3", "--output", str(out_path)]
            )
            self.assertEqual(rc, 0)
            loaded = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(len(loaded["outbounds"]), 3)

    def test_cli_rejects_out_of_range(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "config.json"
            rc = generate_v2ray_config.main(
                ["--torservnum", "255", "--output", str(out_path)]
            )
            self.assertEqual(rc, 1)
            self.assertFalse(out_path.exists())


if __name__ == "__main__":
    unittest.main()
