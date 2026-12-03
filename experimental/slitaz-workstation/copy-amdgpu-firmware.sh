#!/usr/bin/env bash
set -euo pipefail
source_dir=${1:?usage: copy-amdgpu-firmware.sh SOURCE_DIR DEST_DIR}
dest_dir=${2:?usage: copy-amdgpu-firmware.sh SOURCE_DIR DEST_DIR}
mkdir -p "$dest_dir"
shopt -s nullglob
files=("$source_dir"/beige_goby_*.bin "$source_dir"/beige_goby_*.bin.zst)
(("${#files[@]}" > 0)) || { echo "No beige_goby firmware files found in $source_dir" >&2; exit 1; }
for file in "${files[@]}"; do
  name=${file##*/}
  output_name=${name%.zst}
  resolved=$(readlink -f -- "$file")
  [[ -n "$resolved" && -f "$resolved" ]] || { echo "Broken firmware link: $file" >&2; exit 1; }
  tmp=$(mktemp "$dest_dir/.firmware.XXXXXX")
  if zstd -tq "$resolved" >/dev/null 2>&1; then
    zstd -q -dc "$resolved" > "$tmp"
  else
    cat "$resolved" > "$tmp"
  fi
  chmod 0644 "$tmp"
  mv -f "$tmp" "$dest_dir/$output_name"
done
find "$dest_dir" -maxdepth 1 -type f -name 'beige_goby_*.bin' -size +0c | grep -q . || {
  echo "No usable beige_goby firmware was copied." >&2
  exit 1
}
