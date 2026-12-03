# Inventario de ramas e integración

Última conciliación: 2026-12-03.

## Fuente canónica

`main` es la fuente canónica de `CompressOS-HAL`. Los módulos ya integrados en main no deben reimportarse desde ramas antiguas sin comparar sus commits y su árbol de archivos. Las ramas experimentales se conservan para trazabilidad.

## Ramas principales de producto

| Rama | Relación observada con main antes de esta actualización | Propósito | Decisión |
|---|---:|---|---|
| `main` | canónica | HAL, memoria, zVGA y orquestador | mantener como fuente |
| `experimental/slitaz-bare-metal-iso` | 0 commits propios; 1 detrás | ISO SliTaz Cocon BIOS/UEFI | corregir workflow en la rama; no mezclar por nombre |
| `experimental/slitaz-workstation` | 42 ahead / 47 behind | LiveCD Cooking con SD/FFmpeg y Psy Flow Studio | conservar; aplicar solo correcciones necesarias |
| `integration/hal-image-artifacts` | 24 ahead / 46 behind | empaquetado de zVGA y Buildroot config | copiar solo los jobs de artefactos validados a main |
| `factory-compressos` | 39 ahead / 94 behind | portal Factory y operaciones comerciales | no fusionar completa; cambios de página puntuales |
| `exp/business-model-launch` | 1 ahead / 105 behind | tesis comercial, perfiles y provisioning | rescatar documentos selectivos |
| `experimental/hy4002-buildroot` | 1 ahead / 110 behind | kernel/rootfs ARM64 probado en QEMU virt | conservar como laboratorio; no llamar SD image |
| `feature/slitaz-ai-job-orchestrator` | 88 ahead / 46 behind | historial de integración del orquestador | no fusionar completa; main ya contiene el módulo canónico |
| `recovery/import-memory-hal-2026-11-04` | rama histórica atrasada | recuperación de memoria | preservar sin force-push |
| `experimental/slitaz-vulkan-runtime` | experimental | runtime Vulkan SliTaz | revisar antes de reutilizar |
| `experimental/hybrid-runtime-usb` | **directorio, no rama** | scaffold USB Buildroot RAM-only | no declararlo imagen arrancable |

## Otras ramas conservadas

- `coderabbit/linux-compression-vulkan-shader/af0c6584`
- `docs/maintenance-v3-ai-monitor-2026-11-18`
- `docs/sdxl-turbo-rx6500xt-vulkan-2026-11-19`
- `exp/cas-audit-hybrid-buildroot`
- `exp/cas-vram-nvme-routing`
- `exp/lemonade-minimal-linux`
- `exp/memory-supervisor-health`
- `exp/physical-hardware-probe`
- `exp/volatile-memory-shader-pipeline`
- `exp/zvga-hardware-validation`
- `feature/modular-installer-lemonade`
- `feature/optional-nodejs-installer`

Estas ramas son experimentos, documentación o integración histórica. No crear una ISO ni una release desde ellas sin identificar un commit de origen y una prueba reproducible.

## Repositorios satélite

| Repositorio | Rama de trabajo identificada | Estado de integración |
|---|---|---|
| `Fedora-compresSO` | `exp/fast-zram-zswap-daemons` | 1 ahead / 3 behind respecto a main; audit CI, no ISO |
| `archiso` | `master` | workflow único; build actual bloqueada por paquetes initramfs |
| `Compresso-App` | `experimental/gabotv-android`, `experimental/compresso-tv` | 16 y 10 commits ahead; mantener ramas hasta revisar PR |
| `compresso-studio-lasb-core` | `experimental/studio-web-build` | 2 commits ahead; candidata Studio y ZIPs Python |
| `CompressOS-Arcade` | `research/tvbox-hy4002-aurknix`, `exp/yocto-rk3032`, `experimental/arm64-vulkan` | investigación de placas y artefactos PSYZ; no declarar hardware compatible |
| `distribution_aurknix` | `experimental/hy4002-recovery-v02` | recuperación diagnóstica y workflow S905 candidato |
| `psy-video` | `main` | build runtime de Psy Flow Studio; release prerelease por commit |
| `compressos-studio-linux-v7.xx` | `main` | starter AI Studio, no build Linux validada |

## Reglas de sincronización

1. No fusionar ramas divergidas completas por conveniencia.
2. Copiar o cherry-pickear solo los archivos/commits revisados y probar el workflow que los consume.
3. No hacer force-push en ramas de recuperación, fábrica o hardware.
4. Los cambios de workflows deben reducir duplicación y usar filtros de rutas, concurrencia y artefactos nombrados.
5. Un workflow exitoso de configuración no equivale a una ISO; un QEMU `virt` boot no equivale a boot en una caja física.
6. No borrar el historial de ejecuciones fallidas: se conserva como evidencia y se corrige el origen del fallo.
