# CompressOS integration and artifact matrix

This document separates the deployable targets. They share CompressOS-HAL components, but they are not one interchangeable root filesystem.

## SliTaz targets

| Target | Branch / workflow | Included | Validation target |
|---|---|---|---|
| SliTaz Bare Metal | `experimental/slitaz-bare-metal-iso` / **SliTaz Bare Metal ISO** | Cocon desktop, Openbox session, BIOS + UEFI hybrid ISO, memory profile scripts, SysV AI orchestrator, USB read-only model mount, SD CLI, FFmpeg, zVGA engine artifact and bundled RADV runtime | QEMU BIOS + UEFI; Cocon, orchestrator socket, ZRAM markers; engine CPU round-trip and automatic fallback |
| SliTaz Workstation LiveCD | `experimental/slitaz-workstation` / **SliTaz Workstation LiveCD** | Same Cocon/AI/memory/engine components in the non-installed LiveCD workflow | LiveCD QEMU boot checkpoint and remaster preflight |

SliTaz keeps its existing BusyBox/FastRAM memory manager. The AI orchestrator only reads RAM, swap and GTT telemetry; it does not start Fedora's systemd `memoryd` or reconfigure ZRAM/Zswap. This avoids two competing memory managers on the same device. Fedora's `memoryd` remains a Fedora systemd component; ArchISO includes its unit disabled by default, while the Buildroot image follows its own systemd profile.

The orchestrator's `prewarm` action is limited to the configured model/VAE files on the read-only USB mount. It does not launch Android APKs or web applications. `PREWARM_COMMAND` remains empty until a concrete Linux entrypoint, dependencies and resource budget are validated.

Both remasters keep model weights outside the ISO. They are mounted from USB read-only and the orchestrator's page-cache warmup is budgeted; it does not pin model pages. Output is written to `/home/compresso-output`. Persistent output across Live sessions requires a persistent /home or disk installation.

The zVGA artifact is consumed from the `CompressOS-HAL checks` workflow as a relocatable bundle:
- `bin/compresso-engine`
- `bin/compresso-vulkan`
- `libexec/compresso/compresso_engine`
- `shaders/rle.spv` and `rle_shader.h`
- `SOURCE_COMMIT` and `SHA256SUMS`

SliTaz installs the CPU-compatible CLI and Python module, and bundles the Vulkan helper with its loader/RADV dependencies. The remaster verifies the CPU round-trip and automatic-backend fallback. This does **not** prove physical GPU acceleration; RX 6500 XT Vulkan/RADV still needs a hardware test.

## Other CompressOS-HAL targets

| Target | Workflow / artifact | Scope and boundary |
|---|---|---|
| Buildroot config (LTS) | **CompressOS-HAL checks** / `compressos-buildroot-config` | Resolves the external defconfig with Buildroot 2025.02.19; it is a configuration artifact, not a full ISO. |
| Buildroot bare-metal BIOS | **CompressOS-HAL Buildroot Bare Metal BIOS** / `compressos-hal-buildroot-bios` | Separate BIOS-only hybrid image using Buildroot 2026.08 for the AMD Mesa RADV option. It is not the SliTaz Cocon image and does not claim UEFI. |
| ArchISO | Repository `archiso`, workflow **ArchISO + CompressOS-HAL** / `compressos-archiso-hal-x86_64` | Arch releng profile with zVGA and memory HAL. BIOS + UEFI QEMU checkpoints. `compresso-memoryd.service` is included but disabled by default; `zram-generator` is excluded to avoid competing ZRAM managers. |
| Fedora-compresSO experimental memory target | `Fedora-compresSO/exp/fast-zram-zswap-daemons` | Despite the repository name, this branch README targets Linux Mint 22.3 XFCE (Ubuntu 24.04 base), not a Fedora ISO. It contains the experimental ZRAM/Zswap `memoryd` and systemd units. Unit tests passed (run `41899216164`); the `Fedora compresSO build audit` passed (run `46712860784`) but explicitly does not build a LiveISO and published no artifact. Its Buildroot folder is still a scaffold. The orchestrator module has a separate optional Fedora systemd adapter. Neither systemd memory daemon is copied into SliTaz; SliTaz uses BusyBox/SysV and its existing FastRAM manager. |

## Historical engine validation artifacts

- `exp/zvga-hardware-validation`: the HAL checks workflow completed successfully (run `43307651017`). The physical RX 6500 XT execution evidence is recorded in `docs/HARDWARE-VALIDATION-2026-11-12.md`; the workflow run itself did not publish a downloadable artifact.
- `experimental/slitaz-vulkan-runtime`: run `46682161074` published `slitaz-shader-candidate-NOT-ISO` (4.5 KB, shader-only). The newer `compressos-zvga-engine` artifact supersedes it because it carries the CLI, Python package, Vulkan helper, shader, source commit and checksums.

## Applications and adjacent repositories

- `psy-video` is the separate Psy Flow Studio app integration. Its local API talks to the orchestrator; Remotion remains an external runtime configured by the operator. The app is not embedded into the boot ISO.
- `compresso-studio-lasb-core`, branch `experimental/studio-web-build`, has a successful **Studio web candidate validation** run (`46674179672`) with artifacts `studio-web-frontend-candidate` (static `dist/`) and `synthetic-media-baseline` (VP9/Opus sample + ffprobe JSON). The artifacts expire after seven days. The frontend is a web candidate; the app's backend still depends on Node/SQLite and cloud Gemini/Lyria configuration, so it is not a self-contained offline SliTaz module and is not bundled or prewarmed by this ISO.
- `CompressOS-Agent` is a separate Android `Compresso Voice` app (Vosk offline voice, Ktor local receiver/client and PC/Android-TV receivers). Its latest main workflow run `46222506998` failed one Robolectric test pinned to SDK 36 and produced no APK. PR #1 switches the test to API 35 and preserves test reports; the replacement workflow run is pending. This is an Android controller, not a Linux ISO component.
- `Pandarcade-LIFE` has a successful GitHub Pages deployment (run `44455627198`) for a static emulation/wellness portal. The Pages workflow did not expose a downloadable build artifact; its pages are a web prototype, not an arcade OS image.
- `compressos-studio-linux-v7.xx` currently exposes a starter/scaffold README, not a verified Linux package or build artifact.
- `Compresso-App` has separate Android TV branches and successful debug APK artifacts: `experimental/gabotv-android` → run `46932916646`, artifact `GaboTV-Android-debug` (APK + SHA256 + catalog + lint report); `experimental/compresso-tv` → run `46900039142`, artifact `CompressoTV-beta-0.01` (APK + SHA256 + catalog); `experimental/compresso-tv-core-recovery` → run `46848604069`, artifact `CompressoTV-beta-0.02-candidate` (APK). The GaboTV workflow also runs catalog/playlist tests, JavaScript syntax, FFmpeg/FFprobe smoke, Gradle lint/unit tests and catalog audit. These are debug APKs, not release packages; no emulator or physical TV test is recorded. They are separate Android artifacts, not Linux packages for the SliTaz ISO. The root `app/` Android Studio project is separate and has no artifact from these workflows.
- Exact repositories named `compresso-psy-app`, `CompressOS-Factory`, and `CompressOS-Factory-LASB` were not found in the accessible repository search. No artifacts are claimed for them; their exact repository/branch paths are needed before they can be integrated.
- `CompressOS-HAL/factory-compressos` is the Factory/Lab portal branch (includes `laboratorio.html` and `lab.js`). Its **CompressOS Factory Portal** workflow passed (run `47105758197`) and published `compressos-agent-factory-portal` (82.8 KB, static site + loopback support agent + service helper + SQL/docs + SHA256) and `compressos-agent-factory-validation`; GitHub Pages deployment passed (run `47105754621`). This is a web/technician portal, not an ISO. Live Supabase/RLS and technician-session behavior were not tested; CAPTCHA/rate-limit review is still required. The branch is 39 commits ahead and 48 behind `main`, so it is kept isolated rather than merged blindly.
- `CompressOS-Arcade` is a separate arcade hardware/software target; its accessible `main` branch currently exposes a README but no GitHub Actions workflow or downloadable build artifact. It is not folded into the x86_64 desktop/AI ISO.

## CI artifacts from the HAL checks workflow

The workflow publishes separate, named artifacts:
- `compressos-zvga-engine`: relocatable engine + shader bundle with SHA256 manifest.
- `compressos-zvga-engine-diagnostics`: build/test logs and shader build outputs.
- `compressos-memory-subsystem-checks`: unit-test log.
- `compressos-buildroot-config`: resolved Buildroot .config, defconfig and manifest.

Full ISO artifacts are published by their respective SliTaz, Buildroot and ArchISO workflows. A successful GitHub/QEMU run validates the build and virtual boot path; it is not a substitute for testing the actual target GPU, USB model drive, persistent storage, thermals or sustained memory pressure.
