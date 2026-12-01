# CompressOS Bare Metal USB

Runtime x86_64 para el Ryzen 5 3600 y Radeon RX 6500 XT. El workflow [Bare Metal USB](../../.github/workflows/baremetal-usb.yml) construye la imagen híbrida BIOS con Buildroot 2026.08, ISOLINUX, kernel, initramfs comprimido, firmware AMD, RADV, FFmpeg y el motor HAL incluido. Arranca a consola. La prueba de CI expone la imagen como unidad USB virtual y exige un rootfs en RAM y el lanzador HAL presente.

## Alcance y pruebas

- BIOS es el modo incluido en esta construcción. UEFI queda pendiente de implementar y probar.
- El fragmento del kernel solicita AMDGPU y ZRAM con LZ4. El perfil `profiles/rdna2.json` conserva el arranque sin swap automático. Las pruebas físicas deben registrar VRAM y GTT por separado, ya que GTT usa RAM del sistema.
- Cargar y medir los motores desde el USB en una sesión RAM-only. Verificar el artefacto y los datos externos antes de ejecutarlos. No se necesita disco interno para la prueba.
- La cola heterogénea CPU/GPU, las políticas de offload, la carga de un paquete externo verificado y la inferencia Qwen/Wan en hardware siguen como trabajo de instrumentación. La disponibilidad del ejecutable en QEMU es el primer control.

Para telemetría y criterios de integración, consultar `PHASE-0-INSTRUMENTATION.md`, `WORKPLAN.md` y `profiles/rdna2.json`. La estación gráfica y los pesos pertenecen al LiveCD SliTaz Workstation.

## Perfiles de memoria

FastRAM es `zram-fast` del módulo HAL. En esta rama el arranque de referencia es USB BIOS a consola, con rootfs en RAM. La configuración pide soporte ZRAM/LZ4 y el arranque conserva el swap sin activar. La prueba de QEMU comprueba el medio USB y el lanzador, mientras la prueba física debe verificar AMDGPU y el uso de memoria. Consulta el [mapa de ramas](https://github.com/hegonhernandez-pixel/CompressOS-HAL/blob/main/README.md#mapa-de-ramas-y-entregables).
