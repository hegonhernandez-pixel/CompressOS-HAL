# Phase 0 — inference instrumentation

Priority: understand existing SDXL Turbo Boost inference before designing the scheduler or building the USB image. Read-only inspection of the current Mint host first.

## Historical observations (reported in conversation; raw logs not yet recovered or independently verified)
November 20: RX 6500 XT 4 GiB; VRAM used 2.72 GiB; GTT used 6.61 GiB; Lemonade reported GTT 7.59 GiB; 512x512, 4 steps, 47.97–50.85 s. November 17 separate memory snapshot: ZRAM 7.8 GiB configured, 3.1 GiB used, LZ4, NVMe swap unused, zswap disabled. Do not infer causality or simultaneous measurements from separate snapshots. Recover original logs and timestamps before treating numbers as verified.

## Read-only baseline
Inspect /sys/class/drm/card*/device/{gpu_busy_percent,mem_busy_percent,mem_info_vram_total,mem_info_vram_used,mem_info_gtt_total,mem_info_gtt_used,pcie_bw}, free -h, zramctl, swapon --show, /sys/module/zswap/parameters/enabled, /proc/pressure/memory. Missing counters are unsupported, not zero. Next correlate timestamped samples with Lemonade and stable-diffusion.cpp logs, per-thread CPU activity and Vulkan dispatch/transfer traces. Separate shader compilation on CPU from GPU execution; distinguish GTT allocation from actual transfer volume. Consult https://gpuopen.com/ and https://docs.mesa3d.org/drivers/radv.html and https://docs.kernel.org/gpu/amdgpu/driver-misc.html . Verify tool support before tracing.

## Decision gate
Only after baseline and one correlated inference trace, design CPU/GPU scheduling and test 8 vs 10 GiB host budgets and 2 vs 4 physical cores. No performance claim or configuration changes yet. GTT shares host RAM. ZRAM is RAM-backed; zswap requires backing swap. USB is boot bridge; kernel starts before initramfs, which initializes AMDGPU and resident runtime. Precompile kernel and SPIR-V offline. No ISO build until logic is defined.
