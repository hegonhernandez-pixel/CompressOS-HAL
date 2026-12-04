#!/usr/bin/env bash
set -euo pipefail
iso=$1
out=$2
mkdir -p "$out"
for mode in bios uefi; do
  options=(-cdrom "$iso" -boot d)
  if [[ $mode == uefi ]]; then
    ovmf=${OVMF_DIR:-/usr/share/OVMF}
    cp "$ovmf/OVMF_VARS_4M.fd" "$out/vars.fd"
    options=(-machine q35 -drive "if=pflash,format=raw,readonly=on,file=$ovmf/OVMF_CODE_4M.fd" -drive "if=pflash,format=raw,file=$out/vars.fd" -device qemu-xhci -drive "if=none,id=usb,format=raw,readonly=on,file=$iso" -device usb-storage,drive=usb,bootindex=1)
  fi
  qemu-system-x86_64 -accel tcg -m 4096 -smp 2 -nic none -display none -monitor none -no-reboot -serial "file:$out/$mode.log" -smbios type=1,serial=STUDIO_AUDIT "${options[@]}" &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  for ((i=0;i<600;i++)); do
    grep -qs '^STUDIO_V3_GUEST_OK' "$out/$mode.log" && break
    if grep -Eqi "Kernel panic|not syncing|VFS: Unable to mount root" "$out/$mode.log"; then
      tail -80 "$out/$mode.log"
      exit 1
    fi
    kill -0 "$pid" || break
    sleep 1
  done
  grep '^STUDIO_V3_GUEST_OK' "$out/$mode.log" || { tail -80 "$out/$mode.log"; exit 1; }
  kill "$pid"
  wait "$pid" || :
  trap - EXIT
done
