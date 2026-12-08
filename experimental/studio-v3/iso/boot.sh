#!/usr/bin/env bash
set -euo pipefail
iso=$1
out=$(realpath -m "$2")
app=$(cd "$(dirname "$0")" && pwd)
evidence="$out/evidence"
mkdir -p "$evidence"

run_guest() (
  mode=$1
  options=(-cdrom "$iso" -boot d)
  if [[ $mode == uefi ]]; then
    ovmf=${OVMF_DIR:-/usr/share/OVMF}
    cp "$ovmf/OVMF_VARS_4M.fd" "$out/vars.fd" || exit 1
    options=(-machine q35 -drive "if=pflash,format=raw,readonly=on,file=$ovmf/OVMF_CODE_4M.fd" -drive "if=pflash,format=raw,file=$out/vars.fd" -device qemu-xhci -drive "if=none,id=usb,format=raw,readonly=on,file=$iso" -device usb-storage,drive=usb,bootindex=1)
  fi

  log="$out/$mode.log"
  status="$evidence/$mode-qemu-tcg.txt"
  socket_dir=$(mktemp -d /tmp/studio-v3-qmp.XXXXXX) || exit 1
  pid=
  cleanup() {
    if [[ -n $pid ]]; then
      kill "$pid" 2>/dev/null || :
      wait "$pid" || :
    fi
    rm -rf "$socket_dir"
  }
  trap cleanup EXIT

  snapshot() {
    local moment=$1
    if python3 "$app/qmp-screenshot.py" "$socket_dir/monitor" "$evidence/$mode-qemu-tcg-$moment.png" >>"$status" 2>&1; then
      printf 'capture=%s\n' "$moment" >>"$status"
    else
      printf 'capture_failed=%s\n' "$moment" >>"$status"
      return 1
    fi
  }

  printf 'boot_mode=%s\nenvironment=QEMU TCG video virtual\n' "$mode" >"$status"
  : >"$log"
  qemu-system-x86_64 -accel tcg -m 4096 -smp 2 -nic none -display none -monitor none -no-reboot \
    -qmp "unix:$socket_dir/monitor,server=on,wait=off" -serial "file:$log" \
    -smbios type=1,serial=STUDIO_AUDIT "${options[@]}" >"$evidence/$mode-qemu-tcg.stderr.log" 2>&1 &
  pid=$!
  result=timeout
  SECONDS=0
  for checkpoint in 2 15 60 180 599; do
    while (( SECONDS < checkpoint )); do
      grep -qs '^STUDIO_V3_GUEST_OK' "$log" && { result=passed; break 2; }
      grep -Eqi "Kernel panic|not syncing|VFS: Unable to mount root" "$log" && { result=kernel-panic; break 2; }
      kill -0 "$pid" 2>/dev/null || { result=qemu-exited; break 2; }
      sleep 1
    done
    [[ $checkpoint == 599 ]] || snapshot "${checkpoint}s" || :
  done
  if [[ $result == timeout ]] && grep -qs '^STUDIO_V3_GUEST_OK' "$log"; then
    result=passed
  fi
  printf 'guest_result=%s\n' "$result" >>"$status"
  if ! snapshot "$result"; then
    printf '%s\n' "No se pudo guardar la captura final de $mode." >&2
    [[ $result == passed ]] && exit 1
  fi
  grep -q '^STUDIO_V3_GUEST_OK' "$log" || { tail -80 "$log"; exit 1; }
  [[ $result == passed ]]
)

failed=0
for mode in bios uefi; do
  run_guest "$mode" || failed=1
done
exit "$failed"
