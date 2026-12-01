# Module boundaries (planned)

| Path | Responsibility |
|---|---|
| boot/ | UEFI and initramfs configuration |
| loader/ | bounded verified USB/network to RAM transfer |
| shader-compiler/ | offline SPIR-V and cache compatibility |
| memory-pool/ | allocation, accounting, eviction and backpressure |
| scheduler/ | CPU/GPU dependency queues and routing |
| inference/ | Qwen backend adapter |
| benchmarks/ | three acceptance checks from WORKPLAN |

These are planned paths, not implemented components. Keep existing HAL modules unchanged.
