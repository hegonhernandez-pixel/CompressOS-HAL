# Work plan

1. Build minimal kernel + initramfs using Buildroot, UEFI loader and read-only USB payload. Include console, USB storage, tmpfs, checksum tooling. Disable automatic internal disk mounts and swap. First boot in QEMU.
2. Loader reads manifest with payload lengths and SHA-256, checks MemAvailable and reserve before copying, streams in bounded chunks into tmpfs, verifies hashes before atomic rename. Abort cleanly on short read, checksum mismatch or insufficient RAM. Keep USB available until validation completes; release staging buffers. Do not double-copy entire model. Network payloads use HTTPS and trusted manifest; offline fallback.
3. Add AMDGPU firmware, Mesa RADV, Vulkan loader and precompiled SPIR-V. Pipeline cache keyed by device/driver UUID and shader hash; rebuild on mismatch. VGA/UEFI GOP is display only, not compute. Reuse ZVGA where appropriate.
4. Memory pool: track VRAM, host-visible GTT, ordinary RAM, ZRAM and optional explicitly authorized swap separately. GTT consumes host RAM; avoid double counting. Hot tensors in VRAM; bounded staging and asynchronous transfers with fences; backpressure before eviction. ZRAM off by default in first benchmark, then compare. Never treat swap as fast RAM.
5. Scheduler: CPU and GPU independent queues, dependency DAG, bounded in-flight work, CPU affinity with reserved control/I/O capacity. Estimate compute + transfer cost; route independent work concurrently, synchronize dependent layers. Compare CPU-only, GPU-only and hybrid. No speedup claim until measured.
6. Integrate small Qwen GGUF using existing inference backend first; custom kernels later. Network model download optional, not a boot dependency.

## Minimal acceptance
- QEMU boots to RAM console, validates payload and rejects corrupted payload.
- Physical RX 6500 XT executes one compute shader; record actual device and timing.
- One Qwen prompt on CPU/GPU/hybrid; record peak RAM/VRAM, tokens/s and transfer overhead.

No physical boot or benchmark has been performed by this scaffold.
