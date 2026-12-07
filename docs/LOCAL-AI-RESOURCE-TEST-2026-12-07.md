# Hybrid AI resource observations — 2026-12-07

Operator-reported Linux desktop tests, not independent HAL or bare-metal certification.

- AMD RX 6500 XT 4 GiB, Vulkan. Bonsai 1.7B Q1_0: 15 GPU layers requested, context 2048, 41.5 generation tokens/s. Global VRAM 3.3→3.0 GiB and GTT 194→173 MiB after exit; concurrent LLM confounds attribution.
- ZRAM remains enabled. GTT shares system RAM; not an independent memory pool.
- Proposed CPU-resident small agent and GPU-priority diffusion scheduling. Next: isolated baseline, five-layer and CPU-only tests, actual offload verification, memory pressure and watchdog tests. No changes to kernel, swap, boot, or HAL implementation. SkyReels compatibility unverified.
