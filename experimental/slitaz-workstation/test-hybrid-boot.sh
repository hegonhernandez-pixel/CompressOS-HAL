#!/usr/bin/env bash
set -euo pipefail

iso=$(realpath "$1")
logs=$2
requested=${3:-all}
profile=${4:-workstation}
case "$requested" in
    all|bios|uefi) ;;
    *) echo "Boot mode must be all, bios or uefi" >&2; exit 2 ;;
esac
case "$profile" in
    workstation|bare-metal) ;;
    *) echo "Profile must be workstation or bare-metal" >&2; exit 2 ;;
esac
accel=${QEMU_ACCEL:-tcg}
if [[ "$accel" != "tcg" ]]; then
    echo "This CI boot test is pinned to TCG; use QEMU_ACCEL=tcg" >&2
    exit 2
fi
echo "QEMU accelerator: $accel"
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
    for ((attempt=0; attempt<240; attempt++)); do
        if [[ "$profile" == "bare-metal" ]]; then
            if grep -q COMPRESSOS_BARE_METAL_READY "$serial"; then
                for marker in COMPRESSOS_COCON_CONFIG_READY COMPRESSOS_MEMORY_METRICS_READY COMPRESSOS_MEMORY_MONITOR_READY COMPRESSO_ORCH_READY COMPRESSOS_PSY_FLOW_STUDIO_READY COMPRESSOS_ZRAM_READY COMPRESSOS_ZSWAP_AVAILABLE; do
                    grep -q "$marker" "$serial"
                done
                return
            fi
            if grep -q COMPRESSOS_BARE_METAL_BOOT_FAILED "$serial"; then break; fi
        else
            if grep -q COMPRESSOS_WORKSTATION_READY "$serial"; then
                grep -q COMPRESSOS_COCON_READY "$serial"
                grep -q COMPRESSO_ORCH_READY "$serial"
                grep -q COMPRESSOS_PSY_FLOW_STUDIO_READY "$serial"
                grep -q COMPRESSOS_ZRAM_READY "$serial"
                return
            fi
            if grep -q COMPRESSOS_WORKSTATION_BOOT_FAILED "$serial"; then break; fi
        fi
        kill -0 "$pid" 2>/dev/null || break
        sleep 1
    done
    tail -n 120 "$serial" "$logs/$mode-qemu.log" >&2
    exit 1
)

if [[ "$requested" != uefi ]]; then
    boot bios -boot d -cdrom "$iso"
fi
if [[ "$requested" == bios ]]; then exit 0; fi
ovmf=/usr/share/OVMF
test -r "$ovmf/OVMF_CODE_4M.fd"
vars=$(mktemp)
trap 'rm -f "$vars"' EXIT
cp "$ovmf/OVMF_VARS_4M.fd" "$vars"
boot uefi -machine q35 \
    -drive "if=pflash,unit=0,format=raw,readonly=on,file=$ovmf/OVMF_CODE_4M.fd" \
    -drive "if=pflash,unit=1,format=raw,file=$vars" -device qemu-xhci \
    -drive "if=none,id=liveusb,format=raw,file=$iso,readonly=on" \
    -device usb-storage,drive=liveusb,bootindex=1
