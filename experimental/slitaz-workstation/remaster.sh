#!/usr/bin/env bash
set -euo pipefail

base=$1
sd_bin=$2
output=$3
project=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
root=$tmp/root
mkdir -p "$root" "$output"
output=$(realpath "$output")
xorriso -osirrox on -indev "$base" -extract /boot/rootfs.gz "$tmp/rootfs.gz"
xz --format=lzma -dc "$tmp/rootfs.gz" | (cd "$root" && cpio -idmu --quiet --no-absolute-filenames)

# Supply DNS while installing packages inside the guest root.
if [[ -e "$root/etc/resolv.conf" || -L "$root/etc/resolv.conf" ]]; then
  mv "$root/etc/resolv.conf" "$tmp/resolv.conf"
fi
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
chroot "$root" /bin/sh -ec '
  tazpkg recharge
  for pkg in ffmpeg alsa-utils; do
    tazpkg get-install "$pkg"
  done
  command -v amixer
  ffmpeg -version
'
rm "$root/etc/resolv.conf"
if [[ -e "$tmp/resolv.conf" || -L "$tmp/resolv.conf" ]]; then
  mv "$tmp/resolv.conf" "$root/etc/resolv.conf"
fi

runtime=$root/opt/compresso/engine
install -d "$runtime/lib" "$root/usr/local/bin" "$root/usr/share/applications"
install -m 0755 "$sd_bin" "$runtime/sd-cli"
icd=/usr/lib/x86_64-linux-gnu/libvulkan_radeon.so
loader=/usr/lib/x86_64-linux-gnu/libvulkan.so.1
for binary in "$sd_bin" "$icd" "$loader"; do
  test -s "$binary"
  deps=$(ldd "$binary")
  if grep -q 'not found' <<<"$deps"; then
    printf '%s\n' "$deps" >&2
    exit 1
  fi
  while read -r lib; do
    install -m 0755 "$lib" "$runtime/lib/$(basename "$lib")"
  done < <(awk '/=> \// {print $3} /^[[:space:]]*\// {print $1}' <<<"$deps")
done
install -m 0755 "$icd" "$loader" "$runtime/lib/"
install -m 0755 /lib64/ld-linux-x86-64.so.2 "$runtime/lib/"
python3 - "$runtime" <<'PY'
import json
from pathlib import Path
import sys
runtime = Path(sys.argv[1])
source = Path("/usr/share/vulkan/icd.d/radeon_icd.x86_64.json")
data = json.loads(source.read_text())
data["ICD"]["library_path"] = "/opt/compresso/engine/lib/libvulkan_radeon.so"
(runtime / "radeon.json").write_text(json.dumps(data))
PY

# The stock kernel already includes AMDGPU. Add the firmware for RX 6500 XT.
firmware=/lib/firmware/amdgpu
install -d "$root/lib/firmware/amdgpu"
shopt -s nullglob
files=("$firmware"/beige_goby_*.bin "$firmware"/beige_goby_*.bin.zst)
test "${#files[@]}" -gt 0
for file in "${files[@]}"; do
  name=${file##*/}
  case $name in
    *.zst) zstd -dc "$file" > "$root/lib/firmware/amdgpu/${name%.zst}" ;;
    *) install -m 0644 "$file" "$root/lib/firmware/amdgpu/" ;;
  esac
done
install -m 0755 "$project"/sd-cli "$project"/compresso-modelos "$project"/compresso-generar "$root/usr/local/bin/"
install -m 0644 "$project"/compresso-modelos.desktop "$root/usr/share/applications/"
chroot "$root" /usr/local/bin/sd-cli --help > "$output/sd-cli-help.txt"
for option in --mode --diffusion-model --t5xxl --offload-to-cpu; do
  grep -Fq -- "$option" "$output/sd-cli-help.txt"
done
chroot "$root" /usr/local/bin/compresso-modelos --text > "$output/model-catalog.txt"
(cd "$root" && find . -print0 | cpio --null -o -H newc --quiet) | gzip -6 > "$tmp/new-rootfs.gz"
rm -f "$output/CompressOS-SliTaz-Workstation-x86_64.iso"
xorriso -indev "$base" -outdev "$output/CompressOS-SliTaz-Workstation-x86_64.iso" \
  -map "$tmp/new-rootfs.gz" /boot/rootfs.gz -boot_image any replay
(cd "$output" && sha256sum CompressOS-SliTaz-Workstation-x86_64.iso > SHA256SUMS)
