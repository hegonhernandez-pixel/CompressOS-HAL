#!/usr/bin/env bash
set -euo pipefail

base=$1
sd_bin=$2
ffmpeg_bin=$3
output=$4
zvga_dir=$5
app_dir=$6
audio_dir=$7
node_runtime=$8
model_dir=$9
iso_name=CompressOS-SliTaz-Psy-AppFlow-Studio-x86_64.iso
project=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
root=$tmp/root
mkdir -p "$root" "$output"
in_root() {
  env -u TMPDIR -u LD_PRELOAD chroot "$root" "$@"
}
output=$(realpath "$output")
xorriso -osirrox on -indev "$base" -extract /boot/rootfs.gz "$tmp/rootfs.gz"
xz --format=lzma -dc "$tmp/rootfs.gz" | (cd "$root" && cpio -idmu --quiet --no-absolute-filenames)

# Supply DNS while installing packages inside the guest root.
if [[ -e "$root/etc/resolv.conf" || -L "$root/etc/resolv.conf" ]]; then
  mv "$root/etc/resolv.conf" "$tmp/resolv.conf"
fi
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
COMPRESSO_SLITAZ_MIRROR="${COMPRESSO_SLITAZ_MIRROR:-}" in_root /bin/sh -ec '
  for mirror in ${COMPRESSO_SLITAZ_MIRROR:-http://distro.ibiblio.org/slitaz/x86_64/cooking/packages/ http://mirror.slitaz.org/x86_64/cooking/packages/ http://mirror.clarkson.edu/slitaz/x86_64/cooking/packages/}; do
    echo "Trying SliTaz mirror: $mirror"
    printf "%s\n" "$mirror" > /var/lib/tazpkg/mirror
    if tazpkg recharge && test -s /var/lib/tazpkg/packages.info; then
      break
    fi
  done
  test -s /var/lib/tazpkg/packages.info || { echo "Missing package index" >&2; exit 1; }
  for pkg in xorg-server mesa mesa-dri pcmanfm openbox lxpanel cocon cocon-dm cocon-panel cocon-dash cocon-dock cocon-ctrl cocon-files cocon-icons cocon-edit cocon-image cocon-player cocon-prefs cocon-welcome cocon-lock cocon-logout cocon-shot cocon-mon cocon-remote cocon-su cocon-wallpapers wpa_supplicant mpv alsa-utils nano l3afpad python3 nodejs netsurf wget xarchiver zip unzip unrar abiword abiword-plugins gpicview mupdf tazinst tazusb util-linux util-linux-mount util-linux-losetup; do
    tazpkg get-install "$pkg"
  done
  for app in amixer nano l3afpad python3 node netsurf wget xarchiver unzip unrar abiword gpicview tazinst tazusb mount losetup lxtaz-dm cocon-dm cocon-panel cocon-dash cocon-files openbox lxpanel pcmanfm Xorg mpv wpa_supplicant; do
    command -v "$app" || { echo "Falta $app" >&2; exit 1; }
  done
  node --version
  python3 --version
  mpv --version
'
rm "$root/etc/resolv.conf"
if [[ -e "$tmp/resolv.conf" || -L "$tmp/resolv.conf" ]]; then
  mv "$tmp/resolv.conf" "$root/etc/resolv.conf"
fi
cocon_session=$(grep -Ril 'cocon' "$root/usr/share/xsessions" 2>/dev/null | head -n1 || true)
test -n "$cocon_session" || { echo "No se encontró una sesión Cocon en /usr/share/xsessions" >&2; exit 1; }
printf '%s\n' "${cocon_session#"$root"}" > "$output/cocon-session.txt"
test -d "$app_dir" || { echo "Missing Psy-AppFlow-Studio source downloaded from Google Drive" >&2; exit 1; }
test -s "$app_dir/.compressos-appflow-mode" || { echo "Missing Psy-AppFlow-Studio startup mode manifest" >&2; exit 1; }
install -d "$root/opt/psy-appflow-studio"
cp -a "$app_dir/." "$root/opt/psy-appflow-studio/"
if [[ -x "$node_runtime/bin/node" ]]; then
  install -d "$root/opt/node"
  cp -a "$node_runtime/." "$root/opt/node/"
  install -d "$root/usr/local/bin"
  ln -sf /opt/node/bin/node "$root/usr/local/bin/node"
  ln -sf /opt/node/bin/npm "$root/usr/local/bin/npm"
  ln -sf /opt/node/bin/npx "$root/usr/local/bin/npx"
  in_root node --version
  in_root npm --version
fi
if [[ -s "$app_dir/requirements.txt" ]]; then
  in_root tazpkg get-install python3-pip
  in_root tazpkg get-install python3-venv
  in_root python3 -m venv /opt/psy-appflow-studio/.venv
  in_root /opt/psy-appflow-studio/.venv/bin/python -m pip install --disable-pip-version-check --no-cache-dir -r /opt/psy-appflow-studio/requirements.txt
fi
install -D -m 0755 "$project/psy-appflow-studio" "$root/etc/init.d/psy-appflow-studio"
install -D -m 0644 "$project/psy-appflow-studio.env" "$root/etc/compresso/psy-appflow-studio.env"
install -D -m 0644 "$project/psy-appflow-studio.desktop" "$root/usr/share/applications/psy-appflow-studio.desktop"
install -d "$root/usr/share/compresso/audio"
test -d "$audio_dir" || { echo "Missing extracted Ventoy audio assets" >&2; exit 1; }
audio_count=$(find "$audio_dir" -type f | grep -Eic "\\.(mp3|wav|flac|ogg|opus|m4a|aac|wma|aiff|aif|ape)$" || true)
test "$audio_count" -gt 0 || { echo "No audio assets were extracted from Ventoy archives" >&2; exit 1; }
cp -a "$audio_dir/." "$root/usr/share/compresso/audio/"
(cd "$root/usr/share/compresso/audio" && find . -type f ! -name AUDIO-SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > AUDIO-SHA256SUMS)
cp "$app_dir/BUILD-MANIFEST.txt" "$output/psy-appflow-studio-runtime.txt"
printf 'audio_asset_count=%s\\n' "$audio_count" > "$output/audio-assets.txt"
test -d "$model_dir" || { echo "Missing merged model/tensor assets" >&2; exit 1; }
test -s "$model_dir/MODEL-ASSET-MANIFEST.txt" || { echo "Missing model/tensor inventory" >&2; exit 1; }
install -d "$root/mnt/compresso-models" "$root/etc/compresso"
cp -a "$model_dir/." "$root/mnt/compresso-models/"
cp "$model_dir/MODEL-ASSET-MANIFEST.txt" "$root/etc/compresso/model-assets-manifest.txt"
cp "$model_dir/MODEL-ASSET-MANIFEST.txt" "$output/MODEL-ASSET-MANIFEST.txt"
if [[ -x "$root/opt/node/bin/node" ]]; then
  in_root node --version > "$output/node-runtime-version.txt"
fi


runtime=$root/opt/compresso/engine
install -d "$runtime/lib" "$root/usr/local/bin" "$root/usr/share/applications"
install -m 0755 "$sd_bin" "$runtime/sd-cli"
install -m 0755 "$ffmpeg_bin" "$runtime/ffmpeg"
icd=/usr/lib/x86_64-linux-gnu/libvulkan_radeon.so
loader=/usr/lib/x86_64-linux-gnu/libvulkan.so.1
vulkan_bin="$zvga_dir/bin/compresso-vulkan"
test -x "$zvga_dir/bin/compresso-engine"
test -x "$vulkan_bin"
(cd "$zvga_dir" && sha256sum -c SHA256SUMS)
for binary in "$sd_bin" "$ffmpeg_bin" "$icd" "$loader" "$vulkan_bin"; do
  test -s "$binary"
  deps=$(env -u LD_PRELOAD ldd "$binary")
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
matches = []
for directory in (Path("/usr/share/vulkan/icd.d"), Path("/etc/vulkan/icd.d")):
    for source in sorted(directory.glob("*.json")):
        data = json.loads(source.read_text())
        if Path(data.get("ICD", {}).get("library_path", "")).name == "libvulkan_radeon.so":
            matches.append((source, data))
if not matches:
    raise SystemExit("RADV ICD descriptor not found; inspect mesa-vulkan-drivers package")
source, data = matches[0]
print(f"RADV ICD: {source}")
data["ICD"]["library_path"] = "/opt/compresso/engine/lib/libvulkan_radeon.so"
(runtime / "radeon.json").write_text(json.dumps(data))
PY
install -m 0755 "$vulkan_bin" "$runtime/compresso-vulkan"
install -m 0755 "$zvga_dir/bin/compresso-engine" "$root/usr/local/bin/"
install -d "$root/usr/local/libexec/compresso" "$root/usr/share/compresso/shaders"
cp -a "$zvga_dir/libexec/compresso/compresso_engine" "$root/usr/local/libexec/compresso/"
find "$root/usr/local/libexec/compresso/compresso_engine" -type d -name __pycache__ -prune -exec rm -rf {} +
cat > "$root/usr/local/bin/compresso-vulkan" <<'EOF_VULKAN'
#!/bin/sh
set -eu
export LD_LIBRARY_PATH="/opt/compresso/engine/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export VK_ICD_FILENAMES="/opt/compresso/engine/radeon.json"
exec /opt/compresso/engine/lib/ld-linux-x86-64.so.2 --library-path /opt/compresso/engine/lib /opt/compresso/engine/compresso-vulkan "$@"
EOF_VULKAN
chmod 0755 "$root/usr/local/bin/compresso-vulkan"
spirv-val --target-env vulkan1.0 "$zvga_dir/shaders/rle.spv"
install -m 0644 "$zvga_dir/shaders/rle.spv" "$zvga_dir/shaders/rle_shader.h" "$zvga_dir/SOURCE_COMMIT" "$root/usr/share/compresso/shaders/"
(cd "$root/usr/share/compresso/shaders" && sha256sum rle.spv rle_shader.h SOURCE_COMMIT > SHA256SUMS)

# The stock kernel already includes AMDGPU. Add the firmware for RX 6500 XT.
firmware=/lib/firmware/amdgpu
bash "$project/copy-amdgpu-firmware.sh" "$firmware" "$root/lib/firmware/amdgpu"

install -m 0755 "$project"/sd-cli "$project"/compresso-modelos "$project"/compresso-generar "$root/usr/local/bin/"
install -m 0644 "$project"/compresso-modelos.desktop "$root/usr/share/applications/"
install -m 0755 "$project"/compresso-avi "$project"/compresso-ffmpeg "$project"/compresso-fast-ram \
  "$project"/verify-desktop "$root/usr/local/bin/"
memory="$project/../../modules/memory"
install -d "$root/usr/libexec/compresso" "$root/etc/compresso"
install -m 0644 "$memory/src/compresso/"{memoryd,profilectl}.py "$root/usr/libexec/compresso/"
install -m 0644 "$memory/config/memory.conf" "$root/etc/compresso/memory.conf"
install -m 0755 "$project"/compresso-{perfil-ram,arranque-memoria} "$root/usr/local/bin/"
orch="$project/../../modules/ai-orchestrator"
install -d "$root/usr/libexec/compresso" "$root/etc/compresso" "$root/var/log/compresso" "$root/var/lib/compresso/jobs" "$root/run/compresso" "$root/home/compresso-output/.tmp" "$root/usr/share/doc/compresso"
install -m 0755 "$orch/src/orchestratord.py" "$orch/src/cache_pages.py" "$root/usr/libexec/compresso/"
install -m 0755 "$orch/bin/compresso-orch" "$orch/bin/compresso-models-mount" "$root/usr/local/bin/"
install -m 0644 "$orch/config/orchestrator.conf" "$root/etc/compresso/orchestrator.conf"
install -m 0755 "$orch/init.d/compresso-orchd" "$root/etc/init.d/compresso-orchd"
install -m 0644 "$orch/README.md" "$root/usr/share/doc/compresso/AI-ORCHESTRATOR.md"
in_root python3 -m py_compile /usr/libexec/compresso/orchestratord.py /usr/libexec/compresso/cache_pages.py /usr/local/bin/compresso-orch
in_root /usr/local/bin/compresso-orch --help > "$output/orchestrator-cli-help.txt"
in_root /usr/local/bin/compresso-engine status --backend cpu > "$output/compresso-engine-status.txt"
printf 'CompressOS-HAL CPU engine roundtrip\n' | in_root /usr/local/bin/compresso-engine compress --backend cpu > "$tmp/compresso-engine.bin"
in_root /usr/local/bin/compresso-engine decompress --backend cpu < "$tmp/compresso-engine.bin" > "$tmp/compresso-engine.out"
printf 'CompressOS-HAL CPU engine roundtrip\n' | cmp - "$tmp/compresso-engine.out"
printf 'cpu_roundtrip=passed\n' > "$output/compresso-engine-roundtrip.txt"
in_root /usr/local/bin/compresso-engine status --backend auto > "$output/compresso-engine-auto-status.txt"
printf 'CompressOS-HAL automatic backend roundtrip\n' | timeout 20 chroot "$root" /usr/local/bin/compresso-engine compress --backend auto > "$tmp/compresso-engine-auto.bin"
in_root /usr/local/bin/compresso-engine decompress --backend cpu < "$tmp/compresso-engine-auto.bin" > "$tmp/compresso-engine-auto.out"
printf 'CompressOS-HAL automatic backend roundtrip\n' | cmp - "$tmp/compresso-engine-auto.out"
printf 'auto_roundtrip=passed\n' > "$output/compresso-engine-auto-roundtrip.txt"
in_root /usr/local/bin/compresso-fast-ram --status > "$output/hal-memory-status.txt"
in_root /usr/local/bin/compresso-perfil-ram list > "$output/hal-memory-profiles.txt"
for profile in zram-fast zswap-first hybrid-exp; do
  grep -Fq "$profile" "$output/hal-memory-profiles.txt"
done
install -D -m 0644 "$project/CAMBIOS.md" "$root/usr/share/doc/compresso/CAMBIOS.md"
install -m 0644 "$project/INICIO.md" "$root/usr/share/doc/compresso/INICIO.md"
install -m 0755 "$project/compresso-live" "$root/etc/init.d/compresso-live"
python3 - "$root/etc/rcS.conf" <<'PY_INIT'
from pathlib import Path
import re
import sys
path = Path(sys.argv[1])
data = path.read_text()
updated, count = re.subn(r'^RUN_DAEMONS="([^"]*)"$',
                         lambda match: 'RUN_DAEMONS="' + (match[1] + ' compresso-orchd compresso-live').strip() + '"',
                         data, flags=re.MULTILINE)
if count != 1:
    raise SystemExit("Stock SliTaz daemon list missing or ambiguous")
path.write_text(updated)
PY_INIT
# Workstation remains RAM-only for swap, including when installed to disk.
python3 - "$root/etc/init.d/system.sh" <<'PY_SWAP'
from pathlib import Path
import sys
path = Path(sys.argv[1])
data = path.read_text()
match = "if ! grep -q 'noswap' /proc/cmdline; then"
if data.count(match) != 1:
    raise SystemExit("Stock SliTaz swap guard missing or ambiguous")
path.write_text(data.replace(match, "if [ ! -x /usr/local/bin/compresso-fast-ram ] && ! grep -q 'noswap' /proc/cmdline; then # Workstation uses only ZRAM"))
PY_SWAP
grep -Fq '# Workstation uses only ZRAM' "$root/etc/init.d/system.sh"

mkdir -p "$root/dev/shm"
if [[ $(stat -f -c %T "$root/dev/shm") != tmpfs ]]; then
  mount -t tmpfs -o mode=1777,size=128m tmpfs "$root/dev/shm"
  trap 'umount "$root/dev/shm" && rm -rf "$tmp"' EXIT
fi
in_root /usr/local/bin/compresso-ffmpeg -hide_banner -filters > "$output/ffmpeg-filters.txt" 2>&1
grep -w scale_vulkan "$output/ffmpeg-filters.txt"
in_root /usr/local/bin/compresso-ffmpeg -v error \
  -f lavfi -i color=c=blue:s=320x240:d=0.4 -c:v mpeg4 /dev/shm/test.avi
in_root /usr/bin/env COMPRESSO_AVI_BACKEND=cpu /usr/local/bin/compresso-avi /dev/shm/test.avi /dev/shm/out.avi
in_root /usr/local/bin/compresso-ffmpeg -v error -i /dev/shm/out.avi -f null -
if mountpoint -q "$root/dev/shm"; then umount "$root/dev/shm"; fi
rm -f "$root/dev/shm/test.avi" "$root/dev/shm/out.avi"
trap 'rm -rf "$tmp"' EXIT

xorriso -osirrox on -indev "$base" -extract /boot/grub/grub.cfg "$tmp/grub.cfg"
grep -q 'root=/dev/null autologin' "$tmp/grub.cfg"
sed -i 's|root=/dev/null autologin|root=/dev/null autologin noswap zswap.enabled=0 console=ttyS0,115200n8 console=tty0|' "$tmp/grub.cfg"
cat >> "$tmp/grub.cfg" <<'EOF'

menuentry "SliTaz Bare Metal - Recuperacion" {
    linux /boot/bzImage rw root=/dev/null nomodeset module_blacklist=amdgpu,radeon,zram noswap zswap.enabled=0 compresso_ram=off compresso_recovery=1 console=tty0 console=ttyS0,115200n8
    initrd /boot/rootfs.gz
}

menuentry "CompressOS Live con /home persistente (UUID de USB)" {
    echo "Introduce solo el UUID de la particion para /home (sin UUID=):"
    read home_uuid
    if [ -n "$home_uuid" ]; then
        linux /boot/bzImage rw root=/dev/null autologin noswap zswap.enabled=0 home=$home_uuid console=ttyS0,115200n8 console=tty0
        initrd /boot/rootfs.gz
    fi
}
EOF

in_root /usr/local/bin/sd-cli --help > "$output/sd-cli-help.txt"
for option in --mode --diffusion-model --high-noise-diffusion-model --t5xxl --llm --clip_l --clip_g --offload-to-cpu; do
  grep -Fq -- "$option" "$output/sd-cli-help.txt"
done
in_root /usr/local/bin/compresso-modelos --text > "$output/model-catalog.txt"
(cd "$root" && find . -print0 | cpio --null -o -H newc --quiet) | gzip -6 > "$tmp/new-rootfs.gz"
rm -f "$output/$iso_name"
xorriso -indev "$base" -outdev "$output/$iso_name" \
  -padding 0 -map "$tmp/new-rootfs.gz" /boot/rootfs.gz -map "$tmp/grub.cfg" /boot/grub/grub.cfg -boot_image any replay
(cd "$output" && sha256sum "$iso_name" > SHA256SUMS)
