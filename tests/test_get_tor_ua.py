import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "downloader" / "run"))

import get_tor_ua

SAMPLE_MILESTONE = """\
# Mozilla milestone
128.9.0
"""

SAMPLE_RFPH = """\
#ifndef __nsRFPService_h__
#  define SPOOFED_UA_OS "Windows NT 10.0; Win64; x64"
#define LEGACY_UA_GECKO_TRAIL "20100101"
#endif
"""


class TestGetTorUa(unittest.TestCase):
    def test_parse_default_branch(self) -> None:
        payload = json.dumps({"default_branch": "tor-browser-128.9.0esr-14.5-1"})
        self.assertEqual(
            get_tor_ua.parse_default_branch(payload),
            "tor-browser-128.9.0esr-14.5-1",
        )

    def test_parse_default_branch_missing(self) -> None:
        with self.assertRaises(KeyError):
            get_tor_ua.parse_default_branch(json.dumps({"name": "tor-browser"}))

    def test_parse_user_agent(self) -> None:
        ua = get_tor_ua.parse_user_agent(SAMPLE_MILESTONE, SAMPLE_RFPH)
        self.assertEqual(
            ua,
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) "
            "Gecko/20100101 Firefox/128.0",
        )

    def test_parse_user_agent_missing_defines(self) -> None:
        with self.assertRaises(ValueError):
            get_tor_ua.parse_user_agent(SAMPLE_MILESTONE, "// empty")

    def test_update_aria2_conf_replaces_and_noops(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conf_path = Path(tmpdir) / "aria2.conf"
            conf_path.write_text(
                "dir=/data\nuser-agent=OldUA/1.0\n", encoding="utf-8"
            )
            new_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0"

            changed = get_tor_ua.update_aria2_conf(str(conf_path), new_ua)
            self.assertTrue(changed)
            self.assertIn(f"user-agent={new_ua}\n", conf_path.read_text(encoding="utf-8"))

            changed_again = get_tor_ua.update_aria2_conf(str(conf_path), new_ua)
            self.assertFalse(changed_again)

    def test_update_aria2_conf_appends_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conf_path = Path(tmpdir) / "aria2.conf"
            conf_path.write_text("dir=/data\n", encoding="utf-8")
            new_ua = "TestUA/1.0"

            changed = get_tor_ua.update_aria2_conf(str(conf_path), new_ua)
            self.assertTrue(changed)
            self.assertEqual(
                conf_path.read_text(encoding="utf-8"),
                "dir=/data\nuser-agent=TestUA/1.0\n",
            )


if __name__ == "__main__":
    unittest.main()
