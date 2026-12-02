#!/usr/bin/env bash
set -euo pipefail

iso=$(realpath "$1")
logs=$2
accel=tcg
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=kvm; fi
ram=$(awk '/MemAvailable:/ {print int($2/1024)}' /proc/meminfo)
if ((ram >= 6144)); then guest_ram=4096
elif ((ram >= 4096)); then guest_ram=3072
else echo "Insufficient host RAM: ${ram} MiB" >&2; exit 1
fi

boot() (
    mode=$1
    shift
    serial="$logs/$mode-boot.log"
    : > "$serial"
    qemu-system-x86_64 -accel "$accel" -m "$guest_ram" -smp 2 -vga std \
        -display none -serial "file:$serial" -monitor none -no-reboot "$@" > "$logs/$mode-qemu.log" 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
    for ((attempt=0; attempt<900; attempt++)); do
        if grep -q COMPRESSOS_WORKSTATION_READY "$serial"; then
            grep -q COMPRESSOS_ZRAM_READY "$serial"
            return
        fi
        if grep -q COMPRESSOS_WORKSTATION_BOOT_FAILED "$serial"; then break; fi
        kill -0 "$pid" 2>/dev/null || break
        sleep 1
    done
    tail -100 "$serial" "$logs/$mode-qemu.log" >&2
    exit 1
)

boot bios -boot d -cdrom "$iso"
ovmf=/usr/share/OVMF/OVMF_CODE_4M.fd
test -r "$ovmf"
boot uefi -bios "$ovmf" -device qemu-xhci \
    -drive "if=none,id=liveusb,format=raw,file=$iso,readonly=on" \
    -device usb-storage,drive=liveusb,bootindex=1
