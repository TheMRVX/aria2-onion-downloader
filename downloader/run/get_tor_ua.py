#!/usr/bin/env python3
"""
Heavily modified based on the original script by @mai-gh
https://github.com/mai-gh/get_tor_ua

This script fetches the default branch of the Tor Browser GitLab repository,
retrieves the latest milestone version, and constructs a User-Agent string
based on the values found in the repository. It then updates aria2.conf with
the new User-Agent string.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

GITLAB_HOST = "https://gitlab.torproject.org"
PROJECT_PATH = "tpo/applications/tor-browser"
REQUEST_TIMEOUT_SECONDS = 15

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) "
        "Gecko/20100101 Firefox/128.0"
    ),
}


def fetch_text(url: str, timeout: int = REQUEST_TIMEOUT_SECONDS) -> str:
    """Fetch UTF-8 text content from a URL with an explicit timeout."""
    req = urllib.request.Request(method="GET", url=url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} from {url}")
        return response.read().decode("utf-8")


def parse_default_branch(project_json: str) -> str:
    """Extract default_branch from GitLab project API JSON."""
    project_data = json.loads(project_json)
    branch = project_data.get("default_branch")
    if not branch:
        raise KeyError("Could not find 'default_branch' in API response.")
    return branch


def parse_user_agent(milestone_raw: str, rfph_raw: str) -> str:
    """Construct the Tor Browser User-Agent string from milestone.txt and nsRFPService.h."""
    milestone_lines = [line.strip() for line in milestone_raw.splitlines()]
    last_milestone_line = next((line for line in reversed(milestone_lines) if line), None)
    if not last_milestone_line:
        raise ValueError("Could not find a valid version line in milestone.txt.")

    spoofed_version = last_milestone_line.split(".")[0]
    if not spoofed_version.isdigit():
        raise ValueError(
            f"Extracted spoofed_version '{spoofed_version}' is not purely numeric."
        )

    spoofed_ua_os_lines = [
        line for line in rfph_raw.splitlines() if "#  define SPOOFED_UA_OS" in line
    ]
    gecko_trail_lines = [
        line for line in rfph_raw.splitlines() if "#define LEGACY_UA_GECKO_TRAIL" in line
    ]

    if not spoofed_ua_os_lines:
        raise ValueError("Could not find '#  define SPOOFED_UA_OS' in nsRFPService.h")
    if not gecko_trail_lines:
        raise ValueError(
            "Could not find '#define LEGACY_UA_GECKO_TRAIL' in nsRFPService.h"
        )

    try:
        spoofed_ua_os = spoofed_ua_os_lines[0].split('"')[1]
        gecko_trail = gecko_trail_lines[0].split('"')[1]
    except IndexError as exc:
        raise ValueError(
            "Could not parse SPOOFED_UA_OS or LEGACY_UA_GECKO_TRAIL from nsRFPService.h"
        ) from exc

    return (
        f"Mozilla/5.0 ({spoofed_ua_os}; rv:{int(spoofed_version)}.0) "
        f"Gecko/{int(gecko_trail)} Firefox/{int(spoofed_version)}.0"
    )


def update_aria2_conf(conf_file_path: str, user_agent_string: str) -> bool:
    """Update or append user-agent in aria2.conf. Returns True if file changed."""
    with open(conf_file_path, "r", encoding="utf-8") as file:
        conf_content = file.read()

    target_ua_line = f"user-agent={user_agent_string}"
    regex_pattern = r"user-agent=.*"
    existing_ua_match = re.search(regex_pattern, conf_content)

    if existing_ua_match:
        existing_ua_line = existing_ua_match.group(0).strip()
        if existing_ua_line == target_ua_line:
            print(
                f"User-Agent in '{conf_file_path}' already matches "
                f"'{user_agent_string}'. No changes needed."
            )
            return False
        print(f"Existing User-Agent '{existing_ua_line}' found; updating.")
    else:
        print("No existing User-Agent line found in the configuration file.")

    updated_conf_content, num_subs = re.subn(
        regex_pattern, target_ua_line, conf_content, count=1
    )

    if num_subs > 0:
        print(f"Replaced User-Agent in {conf_file_path}: {user_agent_string}")
    elif conf_content:
        separator = "" if conf_content.endswith("\n") else "\n"
        updated_conf_content = f"{conf_content}{separator}{target_ua_line}"
        print(f"Added User-Agent to {conf_file_path}: {user_agent_string}")
    else:
        print(f"File is empty: {conf_file_path}", file=sys.stderr)
        return False

    if updated_conf_content and not updated_conf_content.endswith("\n"):
        updated_conf_content += "\n"

    with open(conf_file_path, "w", encoding="utf-8") as file:
        file.write(updated_conf_content)

    print(f"Changes Written Successfully to {conf_file_path}")
    return True


def main() -> int:
    url_base = f"{GITLAB_HOST}/{PROJECT_PATH}"
    project_path_encoded = urllib.parse.quote_plus(PROJECT_PATH)
    api_url = f"{GITLAB_HOST}/api/v4/projects/{project_path_encoded}"

    try:
        branch = parse_default_branch(fetch_text(api_url))
        print(f"Successfully fetched default branch: {branch}")

        milestone_url = f"{url_base}/-/raw/{branch}/config/milestone.txt"
        rfph_url = (
            f"{url_base}/-/raw/{branch}/toolkit/components/"
            "resistfingerprinting/nsRFPService.h"
        )
        milestone_raw = fetch_text(milestone_url)
        rfph_raw = fetch_text(rfph_url)
        user_agent_string = parse_user_agent(milestone_raw, rfph_raw)
        print(f"Constructed User-Agent: {user_agent_string}")
    except (urllib.error.URLError, json.JSONDecodeError, KeyError, ValueError, RuntimeError) as exc:
        print(f"Error fetching/parsing Tor Browser User-Agent: {exc}", file=sys.stderr)
        return 1

    conf_file_path = os.environ.get("ARIA2_CONF_PATH", "/conf/aria2.conf")
    try:
        update_aria2_conf(conf_file_path, user_agent_string)
    except OSError as exc:
        print(f"Error updating '{conf_file_path}': {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
