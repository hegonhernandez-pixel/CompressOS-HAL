#!/usr/bin/env bash
set -euo pipefail
app=$(cd "$(dirname "$0")/.." && pwd)
inputs=$(realpath "$1")
mkdir -p "$2"
out=$(realpath "$2")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
root=$work/root
cd "$inputs"
sha256sum -c "$app/iso/inputs.sha256"
unzip -q 15753196525.zip -d "$work/base"
(cd "$work/base" && sha256sum -c SHA256SUMS)
base="$work/base/CompressOS-SliTaz-Bare-Metal-x86_64.iso"
for pair in 'sd 15789642641' 'ff 15789970751' 'zvga 15789502352'; do
  read -r name id <<< "$pair"
  unzip -q "$id.zip" -d "$work/$name"
  (cd "$work/$name" && sha256sum -c SHA256SUMS)
done
runtime="$root/opt/compresso/engine"
mkdir -p "$runtime" "$root/opt/studio-v3/bin" "$root/etc/init.d" "$root/usr/local/bin" "$root/usr/share/applications"
install -m755 "$work/sd/sd-cli" "$work/ff/ffmpeg" "$work/zvga/bin/compresso-vulkan" "$runtime/"
install -m755 "$work/zvga/bin/compresso-engine" "$root/usr/local/bin/"
mkdir -p "$root/usr/local/libexec/compresso" "$root/usr/share/compresso/shaders"
cp -r "$work/zvga/libexec/compresso/compresso_engine" "$root/usr/local/libexec/compresso/"
cp "$work/zvga"/shaders/* "$root/usr/share/compresso/shaders/"
cp -r "$app"/{studio,contracts,compressos-studio,THIRD-PARTY-LICENSES.md} "$root/opt/studio-v3/"
install -Dm755 "$app/iso/smoke.py" "$root/opt/studio-v3/iso/smoke.py"
install -m755 "$app/iso/session" "$root/usr/local/bin/studio-v3"
install -m755 "$app/iso/guest-check" "$root/usr/local/bin/studio-guest-check"
find "$root" -type d -name __pycache__ -prune -exec rm -rf {} +
unzip -p imageio.whl '*/binaries/ffmpeg-linux-x86_64-v7.0.2' > "$root/opt/studio-v3/bin/ffmpeg"
chmod +x "$root/opt/studio-v3/bin/ffmpeg"
unzip -p imageio.whl '*/LICENSE' > "$root/opt/studio-v3/bin/IMAGEIO-LICENSE"
# The locked base's local.sh contains only the stock comment header.
install -m755 "$app/iso/early-zvga" "$root/etc/init.d/local.sh"
python3 "$app/iso/media.py" Ventoy.zip "$root/usr/share/studio-media"
cat > "$root/usr/share/applications/studio-v3.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CompressOS Studio V3
Exec=studio-v3
Categories=AudioVideo;
EOF
cat > "$root/etc/init.d/compresso-live" <<'EOF'
#!/bin/sh
[ "$1" = start ] || exit 0
grep -qw compresso_recovery=1 /proc/cmdline && exit 0
export PATH=/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin
compresso-arranque-memoria >>/var/log/compresso-live.log 2>&1
compresso-engine status --backend auto >>/var/log/compresso-live.log 2>&1
if grep -qsx STUDIO_AUDIT /sys/class/dmi/id/product_serial || grep -qw studio_audit=1 /proc/cmdline; then
    /usr/local/bin/studio-guest-check </dev/null &
fi
EOF
chmod +x "$root/etc/init.d/compresso-live"
(cd "$root" && find . -print0 | LC_ALL=C sort -z | cpio --null -o -H newc --owner=0:0 --quiet) | gzip -n -2 > "$work/studio.gz"
xorriso -osirrox on -indev "$base" -extract /boot/grub/grub.cfg "$work/grub.cfg"
sed -i -E 's|^([[:space:]]*initrd /boot/rootfs.gz)$|\1 /boot/studio.gz|' "$work/grub.cfg"
grep -q 'initrd /boot/rootfs.gz /boot/studio.gz' "$work/grub.cfg"
iso=CompressOS-SliTaz-Studio-V3-x86_64.iso
# Expose the same audit to the installed media and CI via a dedicated boot entry.
python3 - "$work/grub.cfg" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
first=s[s.index('menuentry "SliTaz GNU'):].split('\n}',1)[0]+'\n}'
audit=first.replace(first.splitlines()[0], 'menuentry "Studio V3 audit" {').replace('$i18n_args','lang=en_US kmap=us studio_audit=1')
p.write_text(s+'\n'+audit+'\n')
PY
xorriso -indev "$base" -outdev "$out/$iso" -padding 0 -map "$work/studio.gz" /boot/studio.gz -map "$work/grub.cfg" /boot/grub/grub.cfg -boot_image any replay
python3 "$app/iso/finalize.py" "$out/$iso"
(cd "$out" && sha256sum "$iso" > SHA256SUMS)
