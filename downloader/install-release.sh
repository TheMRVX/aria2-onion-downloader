#!/usr/bin/env bash

set -euo pipefail

V2RAY_VERSION="${V2RAY_VERSION:-v5.53.0}"

# Identify architecture
case "$(uname -m)" in
    'i386' | 'i686')
        MACHINE='32'
        ;;
    'amd64' | 'x86_64')
        MACHINE='64'
        ;;
    'armv5tel')
        MACHINE='arm32-v5'
        ;;
    'armv6l')
        MACHINE='arm32-v6'
        grep -qw 'vfp' /proc/cpuinfo || MACHINE='arm32-v5'
        ;;
    'armv7' | 'armv7l')
        MACHINE='arm32-v7a'
        grep -qw 'vfp' /proc/cpuinfo || MACHINE='arm32-v5'
        ;;
    'armv8' | 'aarch64')
        MACHINE='arm64-v8a'
        ;;
    'mips')
        MACHINE='mips32'
        ;;
    'mipsle')
        MACHINE='mips32le'
        ;;
    'mips64')
        MACHINE='mips64'
        ;;
    'mips64le')
        MACHINE='mips64le'
        ;;
    'ppc64')
        MACHINE='ppc64'
        ;;
    'ppc64le')
        MACHINE='ppc64le'
        ;;
    'riscv64')
        MACHINE='riscv64'
        ;;
    's390x')
        MACHINE='s390x'
        ;;
    *)
        echo "error: The architecture $(uname -m) is not supported." >&2
        exit 1
        ;;
esac

TMP_DIRECTORY="$(mktemp -d)/"
trap 'rm -rf "$TMP_DIRECTORY"' EXIT

ZIP_FILE="${TMP_DIRECTORY}v2ray-linux-${MACHINE}.zip"
DOWNLOAD_LINK="https://github.com/v2fly/v2ray-core/releases/download/${V2RAY_VERSION}/v2ray-linux-${MACHINE}.zip"

download_v2ray() {
    curl -fsSL -H 'Cache-Control: no-cache' -o "$ZIP_FILE" "$DOWNLOAD_LINK" || {
        echo "error: Download failed for $DOWNLOAD_LINK" >&2
        exit 1
    }
    curl -fsSL -H 'Cache-Control: no-cache' -o "${ZIP_FILE}.dgst" "${DOWNLOAD_LINK}.dgst" || {
        echo "error: Download failed for ${DOWNLOAD_LINK}.dgst" >&2
        exit 1
    }
}

verification_v2ray() {
    local expected_sha256 expected_sha512
    expected_sha256="$(awk '/^SHA2-256=/{print $2; exit}' "${ZIP_FILE}.dgst")"
    expected_sha512="$(awk '/^SHA2-512=/{print $2; exit}' "${ZIP_FILE}.dgst")"

    if [ -z "$expected_sha256" ] || [ -z "$expected_sha512" ]; then
        echo "error: Missing SHA2-256 or SHA2-512 digest in ${ZIP_FILE}.dgst" >&2
        exit 1
    fi

    echo "${expected_sha256}  ${ZIP_FILE}" | sha256sum -c - || {
        echo "error: SHA2-256 verification failed for ${ZIP_FILE}" >&2
        exit 1
    }
    echo "${expected_sha512}  ${ZIP_FILE}" | sha512sum -c - || {
        echo "error: SHA2-512 verification failed for ${ZIP_FILE}" >&2
        exit 1
    }
}

decompression() {
    unzip -q "$ZIP_FILE" -d "$TMP_DIRECTORY"
}

install_v2ray() {
    install -m 755 "${TMP_DIRECTORY}v2ray" "/usr/local/bin/v2ray"
    install -d /usr/local/lib/v2ray/
    install -m 644 "${TMP_DIRECTORY}geoip.dat" "/usr/local/lib/v2ray/geoip.dat"
    install -m 644 "${TMP_DIRECTORY}geosite.dat" "/usr/local/lib/v2ray/geosite.dat"
}

information() {
    echo 'installed: /usr/local/bin/v2ray'
    echo 'installed: /usr/local/lib/v2ray/geoip.dat'
    echo 'installed: /usr/local/lib/v2ray/geosite.dat'
    echo "info: V2Ray ${V2RAY_VERSION} is installed."
}

main() {
    download_v2ray
    verification_v2ray
    decompression
    install_v2ray
    information
}

main
