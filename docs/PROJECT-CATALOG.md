# Catálogo técnico y estructura de CompressOS

Fecha de conciliación: 2026-12-03.

## 1. Separación entre negocio e ingeniería

El catálogo comercial público debe mostrar únicamente dos líneas:

### CompressOS Factory
Servicio administrado de habilitación de IA local para PCs Linux y Windows:
- evaluación de hardware y sistema operativo;
- instalación de runtimes y perfiles de trabajo;
- configuración de memoria, GPU y almacenamiento;
- agentes locales de diagnóstico y salud;
- mantenimiento preventivo y por condición;
- soporte remoto limitado, autorizado y auditable.

Perfiles previstos: Creator, Business y Personal. El servicio conserva la propiedad y el control del equipo en manos del cliente. No se debe presentar la telemetría de soporte como vigilancia de contenido.

### CompressOS Arcade
Línea de investigación, adaptación y portación para:
- TV boxes y sticks Android;
- consolas retro y Pandora Box;
- distribuciones y firmware alternativos;
- aplicaciones de cine/TV y emulación;
- perfiles por SoC, placa, DTB, bootloader y memoria.

Arcade no equivale a compatibilidad universal. Cada combinación de placa y firmware requiere identificación y validación de arranque. Los dispositivos sin prueba física permanecen como investigación, no como producto disponible.

**Regla de presentación:** Factory y Arcade son las únicas líneas del área comercial. Labs, modelos, kernels, frameworks, módulos, builds, betas, apps internas y portaciones no verificadas pertenecen al catálogo técnico interno.

## 2. Capas técnicas

| Capa | Responsabilidad | Fuente principal |
|---|---|---|
| Core / HAL | perfiles de memoria, métricas, ZRAM/Zswap, zVGA, daemon y políticas | `CompressOS-HAL/main` |
| Distribuciones | empaquetar el core para SliTaz, Fedora, Mint/Ubuntu, ArchISO y Buildroot | HAL + repositorios de distribución |
| Studio | edición y generación audiovisual local/cloud | `compresso-studio-lasb-core` |
| Apps | Psy Flow Studio, GaboTV/Compresso TV y aplicaciones independientes | `psy-video`, `Compresso-App` |
| Labs | motores, frameworks, shaders, modelos, adaptadores y prototipos | ramas experimentales |
| Arcade | SoC, DTB, boot chain, imágenes, emuladores y portaciones | `CompressOS-Arcade`, `distribution_aurknix` |
| Factory | provisioning, soporte, agente local, perfiles y mantenimiento | rama `factory-compressos` |

## 3. Mapa de repositorios y líneas

### Core y sistemas

- **CompressOS-HAL**: fuente canónica del core. En `main` están `modules/memory`, `modules/zvga` y `modules/ai-orchestrator`.
- **Fedora-compresSO**: integración experimental de memoria y perfiles para Fedora/Mint. La rama `exp/fast-zram-zswap-daemons` no debe confundirse con una ISO Fedora ya publicada.
- **archiso**: constructor ArchISO que integra el HAL. Su workflow actual aún no ha producido una ISO validada.
- **SliTaz Bare Metal**: rama `experimental/slitaz-bare-metal-iso`; objetivo Cocon con arranque BIOS/UEFI.
- **SliTaz Workstation**: rama `experimental/slitaz-workstation`; base SliTaz Cooking x86_64 con Stable Diffusion.cpp Vulkan, FFmpeg y la aplicación Psy Flow Studio.
- **Buildroot**: la rama `integration/hal-image-artifacts` resuelve el defconfig y construye zVGA; el artefacto actual es configuración, no una imagen Buildroot completa.

### Studio y generación audiovisual

- **CompressOS Labs / Studio Core**: el repositorio real es `compresso-studio-lasb-core` (se conserva el slug histórico `lasb`). La rama `experimental/studio-web-build` contiene la candidata web y `python_studio/` contiene GenMedia Studio Pro: Mesop, FastAPI, SQLite, FFmpeg, 24 módulos y pipeline audiovisual de 10 pasos.
- **compressos-studio-linux-v7.xx**: actualmente es un starter de AI Studio, no la fuente canónica de Studio ni un build Linux validado.
- **Psy Flow Studio**: `psy-video/main`; su workflow genera el runtime empaquetado. El runtime se integra en SliTaz mediante un release prerelease versionado por commit.
- **Compresso-App**: `experimental/gabotv-android` contiene la build Android de GaboTV; `experimental/compresso-tv` y `experimental/compresso-tv-core-recovery` son líneas de TV/recuperación.

### Arcade y portaciones

- **CompressOS-Arcade**: ramas `research/tvbox-hy4002-aurknix`, `research/ministick-rk3032-openwrt`, `exp/yocto-rk3032`, `exp/firmware-analysis` y `experimental/arm64-vulkan`.
- **distribution_aurknix**: fork con recuperación USB y un workflow candidato de SD S905. El workflow de recuperación produce una imagen FAT diagnóstica, no un sistema operativo.
- **PSYZ Vulkan probe**: artefactos x86_64 y ARM64 versionados en `CompressOS-Arcade/experimental/arm64-vulkan`; las pruebas ARM64 se hicieron en QEMU/Lavapipe, no en el TV box físico.

### Nombres internos pendientes de ubicar

No se encontró una fuente activa o un artefacto verificable en los repositorios inspeccionados para:
- CompressOS-Dcrypto;
- Psy-hard-studioApp;
- Xupper Crystal;
- XuperRoku;
- Pandora Box S40.

Se conservan como nombres de proyecto/portación pendientes. No se debe crear un release ni declarar una build hasta localizar su repositorio, rama, commit y artefacto.

## 4. Catálogo de motores, frameworks y modelos

### Motores con artefacto de compilación identificado

| Motor | Evidencia | Alcance |
|---|---|---|
| Stable Diffusion.cpp | `slitaz-engine-sd`, compilado con Vulkan | binario x86_64 `sd-cli`; los pesos no están dentro del artefacto |
| FFmpeg 7.1.5 | `slitaz-engine-ffmpeg`, Vulkan y filtro `scale_vulkan` | binario x86_64; las dependencias se resuelven en la ISO/runtime |
| CompressOS zVGA | `compressos-zvga-engine` | CLI CPU/Vulkan, helper, shaders SPIR-V y SHA256 |
| PSYZ Vulkan probe | tarballs ARM64 y x86_64 en Arcade | beta de compatibilidad/rendimiento; no es un backend de producción validado |

### Adaptadores presentes en Studio

El código de Studio documenta adaptadores para SDXL-Turbo, SD 1.5, Stable Diffusion.cpp/GGUF, Qwen Image local, RIFE ncnn Vulkan, Lemonade y proveedores Gemini/Veo/Lyria/NanoBanana/Vertex. La presencia de un adaptador no significa que el modelo esté descargado, que sus pesos estén incluidos o que la inferencia haya sido validada en todos los equipos.

- LTX requiere checkpoints locales en `storage/models/`; sin ellos, FFmpeg sigue siendo el procesador audiovisual disponible.
- Qwen Image está representado por un adaptador; no se encontró un paquete de pesos Qwen Image 2.1 en los artefactos revisados.
- No se encontraron builds o artefactos verificables de Nemotron, Flux o Wan en los repositorios y ramas inspeccionados. Mantenerlos como objetivos pendientes hasta localizar commits y pruebas.

## 5. Matriz inicial de dispositivos Arcade

| Familia | Evidencia encontrada | Estado correcto |
|---|---|---|
| Skyworth HY4002 | informe de laboratorio reporta S905X2; falta confirmar revisión exacta, RAM, DTB y bootloader | investigación; no hay imagen SD validada |
| AURKNIX S905 | upstream enumera Skyworth E900V22C/S905L3A y GameBox X10/S905X4 | no demuestra compatibilidad directa con HY4002 |
| HY4002 Buildroot | kernel/rootfs ARM64 arrancan en QEMU `virt` | artefactos QEMU; explícitamente no es imagen SD |
| Ministick RK3032 / CBX-066-V02 | placa y RAM reportadas en documento; Yocto layer es scaffold | BSP, kernel, GPU/HDMI y boot aún no validados |
| Pandora Box S40 | sin manifest o build verificable localizado | identificación pendiente |
| Allwinner H3 | existe un repositorio llamado `Neo-EmuELEC-H3`, pero no se verificó aquí una build/branch de entrega | objetivo por identificar |

No se debe inferir el SoC de un nombre comercial. Para cada caja, registrar salida de `uname -a`, `/proc/cpuinfo`, `/proc/device-tree/compatible`, `dmesg`, tabla de particiones, DTB y versión de bootloader antes de elegir una imagen.

## 6. Estructura de releases y artefactos

Cada entrega debe quedar en una de estas clases:

1. **Source**: código, submódulo o portación.
2. **Build**: compilación reproducible, con toolchain y commit.
3. **Package**: ZIP/TAR/APK/imagen con manifiesto y SHA256.
4. **Smoke test**: CLI, importación, checksum o prueba de servicio.
5. **Boot test**: arranque QEMU BIOS/UEFI o QEMU ARM64.
6. **Hardware test**: ejecución en el modelo físico exacto.
7. **Release**: artefacto publicado, licencia revisada y notas de compatibilidad.

Manifiesto mínimo por artefacto:
- nombre y versión;
- repositorio, rama y commit;
- workflow y run ID;
- arquitectura, SoC y placa objetivo;
- kernel, bootloader y DTB cuando aplique;
- toolchain y dependencias;
- backend GPU (CPU, Vulkan, GLES, VAAPI);
- modelos/pesos y versiones, si aplica;
- SHA256;
- pruebas realizadas y resultado;
- modo de arranque probado;
- licencia y restricciones de redistribución.

Los artefactos de GitHub Actions expiran según la retención del workflow. Las releases estables deben conservar manifiesto, checksums, notas y licencias.

## 7. Límites de redistribución

- El fork AURKNIX/ROCKNIX declara CC BY-NC-SA para el material cubierto por esa licencia; no comercializar ni redistribuir ese conjunto sin revisar permisos y obligaciones.
- PSYZ contiene componentes con MPL/MIT y rutas marcadas `Unlicensed`; revisar archivo por archivo antes de integrarlo en un producto.
- Para GaboTV, XuperRoku y otras portaciones, conservar los avisos de origen y confirmar autorización de marca, contenido y código antes de comercializar.
