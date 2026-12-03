# Estado de entrega y artefactos — 2026-12-03

## Resumen ejecutivo

La infraestructura ya produce varios artefactos reales, pero todavía no existe una ISO SliTaz final validada ni una ISO ArchISO final. Los fallos se concentran en la conexión de dependencias entre workflows y en una dependencia de paquetes del initramfs. Los artefactos de motores sí se construyeron por separado.

**No marcar una imagen como estable hasta que exista checksum, manifiesto, prueba de arranque y evidencia del modo BIOS/UEFI o hardware correspondiente.**

## Artefactos ya generados

| Entrega | Run | Artefacto | Tamaño aproximado | Estado |
|---|---:|---|---:|---|
| Psy Flow Studio runtime | [47136692924](https://github.com/hegonhernandez-pixel/psy-video/actions/runs/47136692924) | `psy-flow-studio-runtime` | 40.8 MB | Build y empaquetado correctos; prerelease commit-pinned en publicación por el workflow actualizado |
| Stable Diffusion.cpp Vulkan | [47107817220](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47107817220) | `slitaz-engine-sd` | 31.3 MB | Compilación y checksum correctos; binario x86_64 |
| FFmpeg 7.1.5 Vulkan | [47107817220](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47107817220) | `slitaz-engine-ffmpeg` | 10.6 MB | Compilación, `vulkan` y `scale_vulkan` verificados; binario x86_64 |
| zVGA | [47101809907](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47101809907) | `compressos-zvga-engine` | 28.2 KB | Build, pruebas CPU/Vulkan equivalentes y empaquetado correctos |
| Buildroot config | [47101809907](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47101809907) | `compressos-buildroot-config` | 881 B | Defconfig resuelto; no es rootfs ni imagen Buildroot completa |
| GaboTV Android | [47103325980](https://github.com/hegonhernandez-pixel/Compresso-App/actions/runs/47103325980) | `GaboTV-Android-debug` | 4.54 MB | APK debug; no es release firmado ni prueba en TV física |
| Studio web | [46674179672](https://github.com/hegonhernandez-pixel/compresso-studio-lasb-core/actions/runs/46674179672) | `studio-web-frontend-candidate` | 8.08 MB | Candidata frontend |
| Studio synthetic baseline | [46674179672](https://github.com/hegonhernandez-pixel/compresso-studio-lasb-core/actions/runs/46674179672) | `synthetic-media-baseline` | 36.8 KB | Datos sintéticos de prueba |
| Factory portal | [47105758197](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47105758197) | `compressos-agent-factory-portal` | 82.8 KB | Validación y empaquetado correctos |
| HY4002 ARM64 QEMU | [46620900863](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/46620900863) | `hy4002-arm64-qemu-components-NOT-SD-IMAGE` | 8.25 MB | Kernel/rootfs arrancan en QEMU virt; explícitamente no es imagen SD |
| AURKNIX USB recovery | [46825836849](https://github.com/hegonhernandez-pixel/distribution_aurknix/actions/runs/46825836849) | `aurknix-v02-diagnostic` | 66.7 KB | Volumen FAT diagnóstico; no es sistema operativo |
| ArchISO diagnóstico | [47105410767](https://github.com/hegonhernandez-pixel/archiso/actions/runs/47105410767) | `archiso-build-diagnostics` | 1.86 GB | Logs y salida de build; no se produjo ISO |

### Artefactos versionados dentro de repositorios

- Studio Core contiene ZIP acumulativos 01–05, desde 12.5 KB hasta 50.5 KB, más `dist_zips/manifest.json`.
- CompressOS-Arcade contiene `psyz-vulkan-probe-linux-arm64.tar.gz` (32.8 KB) y `psyz-vulkan-probe-linux-x86_64.tar.gz` (35.1 KB), con `SHA256SUMS`.
- Estos archivos versionados no equivalen a releases firmadas ni a validación física de cada destino.

## Workflows y fallos encontrados

### Psy Flow Studio

- Causa anterior: `npm ci` fallaba porque el repositorio no tenía `package-lock.json`; el workflow antiguo de Webpack también generaba ejecuciones fallidas redundantes.
- Corrección aplicada en `psy-video/main`: el build instala dependencias, ejecuta lint/build, poda dependencias de desarrollo, genera el runtime TAR.GZ con manifiesto y checksum; se retiraron los workflows redundantes de Webpack y manual.
- El workflow ahora publica un prerelease versionado por commit desde `main` para que SliTaz pueda consumir una release estable y verificable.
- Run de validación del nuevo flujo: revisar el último run y el tag generado antes de usarlo en una ISO.

### SliTaz Bare Metal

- Run [47126061717](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47126061717): falló antes de generar la ISO.
- La versión anterior fijaba IDs de runs antiguos para SD/FFmpeg y zVGA, y descargaba una etiqueta Psy Flow Studio que devolvía 404.
- No hay artefacto ISO en esa ejecución.
- El workflow contiene comprobaciones de Cocon y de estructura El Torito para BIOS/UEFI; solo cuentan como validadas cuando el nuevo run las completa.

### SliTaz Workstation

- Run [47107817220](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/runs/47107817220): los jobs SD y FFmpeg generaron los dos artefactos listados arriba.
- El job LiveCD falló al descargar la release Psy Flow Studio inexistente; no publicó la ISO final.
- El artefacto de motores puede reutilizarse, pero debe resolverse por nombre de artefacto y run con checksum, no con IDs obsoletos.

### ArchISO

- Run [47105410767](https://github.com/hegonhernandez-pixel/archiso/actions/runs/47105410767): el initramfs pidió `ipconfig`, `nfsmount` y `nbd-client`, que no estaban instalados.
- La corrección prevista es añadir los paquetes que proporcionan esas utilidades al perfil ArchISO (`mkinitcpio-nfs-utils` y `nbd`) o retirar los hooks de netboot/NBD si no se van a soportar.
- Hasta que la build termine y pasen las pruebas BIOS/UEFI, no hay ISO ArchISO entregada.

### Fedora

- El workflow de la rama `exp/fast-zram-zswap-daemons` es un audit/test del módulo. No se encontró artefacto ISO Fedora en la última ejecución revisada.
- La copia experimental de memoria debe seguir separada del gestor canónico de `CompressOS-HAL/main` hasta completar revisión y empaquetado.

### Factory y Apps

- Factory Portal tiene un artefacto CI correcto, pero la configuración real de Supabase, RLS, CAPTCHA y una sesión de soporte de producción requieren validación aparte.
- GaboTV tiene APK debug. Antes de distribuir: firma release, política de contenido, permisos, licencias y prueba en hardware Android TV.
- Studio tiene frontend candidate y ZIPs Python; todavía se debe distinguir el frontend React de GenMedia Studio Pro/Python en el paquete final.

## Objetivos de imagen

| Objetivo | Contenido | Estado |
|---|---|---|
| SliTaz Bare Metal | Cocon, BIOS/UEFI, HAL memory, zVGA, AI orchestrator, Psy Flow Studio y motores SD/FFmpeg | bloqueado por referencias obsoletas y runtime Psy; sin ISO |
| SliTaz Cooking Workstation | base Cooking x86_64, Cocon, SD/FFmpeg Vulkan, zVGA, Psy Flow Studio y orquestador | motores construidos; ISO no validada |
| SliTaz HAL-Lite | FastRAM, perfiles ZRAM/Zswap, métricas/monitor, supervisor y zVGA, sin modelos ni apps pesadas | perfil de imagen pendiente |
| Artefactos SD/FFmpeg | binarios, checksums, commit fuente, dependencias y notas de compatibilidad | SD y FFmpeg construidos; conservarlos en releases |
| ArchISO HAL | HAL + zVGA + memoria | build bloqueada por paquetes initramfs |
| Buildroot ARM64 | configuración y módulos HAL para portación de cajas | defconfig y QEMU HY4002 disponibles; sin imagen de placa |

**Importante:** las ISOs SliTaz actuales son x86_64. No se pueden arrancar directamente en una caja ARM64 S905/RK3032. Para las cajas se necesita una build ARM64, bootloader/DTB y validación del SoC exacto. El HAL-Lite x86_64 sirve para validar el conjunto de módulos en PC; no demuestra compatibilidad ARM.

## Criterio de cierre

Una entrega solo pasa a `release-candidate` cuando tiene:
- workflow completo en verde;
- artefacto con nombre versionado;
- `BUILD-MANIFEST.txt` y `SHA256SUMS`;
- dependencias declaradas;
- pruebas CLI y smoke test;
- prueba BIOS/UEFI para ISOs x86_64;
- prueba QEMU ARM64 y, finalmente, arranque físico para cada caja;
- licencia y origen revisados.

Los artefactos de Actions tienen retención limitada. La publicación estable debe copiar los archivos finales a una GitHub Release después de completar la validación correspondiente.
