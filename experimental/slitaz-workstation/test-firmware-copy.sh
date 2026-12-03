#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
src="$tmp/source"
dst="$tmp/dest"
mkdir -p "$src" "$dst"
printf 'plain-firmware\n' > "$src/beige_goby_plain.bin"
printf 'compressed-firmware\n' | zstd -q -c > "$src/beige_goby_compressed.bin.zst"
ln -s beige_goby_plain.bin "$src/beige_goby_link.bin.zst"
ln -s beige_goby_compressed.bin.zst "$src/beige_goby_zstlink.bin"
bash "$project/copy-amdgpu-firmware.sh" "$src" "$dst"
printf 'plain-firmware\n' | cmp - "$dst/beige_goby_plain.bin"
printf 'plain-firmware\n' | cmp - "$dst/beige_goby_link.bin"
printf 'compressed-firmware\n' | cmp - "$dst/beige_goby_compressed.bin"
printf 'compressed-firmware\n' | cmp - "$dst/beige_goby_zstlink.bin"
echo FIRMWARE_SYMLINK_TESTS_OK
