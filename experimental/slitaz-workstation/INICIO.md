# LiveCD, instalación y AVI

- **Live**: el menú predeterminado arranca en RAM. Usa «CompressOS Live con /home persistente» e introduce el UUID de una partición USB destinada a /home. Comprueba el UUID con `blkid`. En CD, la persistencia requiere otro dispositivo grabable.
- **Instalación**: abre Tazinst desde el escritorio y selecciona una partición preparada. Verifica el destino antes de instalar. El workflow comprueba la presencia del instalador, el arranque Live y los modos El Torito. La instalación en disco requiere una prueba independiente.
- **Memoria Live**: los perfiles originales de CompressOS-HAL se entregan en espera. `compresso-perfil-ram list` enumera FastRAM (`zram-fast`), Zswap (`zswap-first`) e híbrido experimental. `compresso-fast-ram --status` consulta el módulo. Para activar FastRAM manualmente en Live, ejecutar `compresso-fast-ram` como administrador con la configuración de fábrica. La sesión normal inicia sin swap activo.
- **AVI**: `compresso-avi entrada.mp4 salida.avi` usa temporales en /dev/shm. `COMPRESSO_AVI_BACKEND=vulkan` exige escalado en GPU. El valor `auto` permite recuperación en CPU. La CPU codifica MPEG-4 y PCM y empaqueta AVI con un presupuesto del 25% de hilos por etapa. El porcentaje no es una cuota de uso de GPU ni un límite global de CPU.
- **Utilidades**: Nano y L3afpad para TXT/SH, Python 3, Node.js, Xarchiver con ZIP/RAR, AbiWord para DOC, Firefox/MuPDF para PDF y GPicView para PNG. Monta una ISO en lectura con `mount -o loop,ro /ruta/archivo.iso /mnt/iso` como administrador sobre un punto vacío ya creado.
- **Alcance**: la prueba de CI del AVI usa CPU. Vulkan y RADV de la RX 6500 XT, la persistencia física y la instalación en disco tienen recorridos separados de prueba. El vigilante de IA mixta pertenece a otra entrega.

## Instalación en disco con Zswap

Tras instalar con Tazinst, preparar y comprobar una partición o archivo swap **del sistema instalado**. Indicar su ruta estable en `BACKING_SWAP` de `/etc/compresso/memory.conf` y ejecutar como administrador `compresso-perfil-ram set zswap-first`. Añadir `compresso_zswap=1 zswap.enabled=1` a la entrada de GRUB del sistema instalado. Al arrancar, el módulo HAL aplica Zswap sobre ese único respaldo explícito. El hook omite la sesión Live y el sistema en RAM. Verificar `cat /sys/module/zswap/parameters/enabled` (Y) y `cat /proc/swaps`. Se requiere soporte Zswap en el kernel.

## Motores y pesos

`compresso-generar` admite `sdxl-turbo-gguf`, `wan2.2-ti2v-5b`, `wan2.2-i2v-a14b` (imagen inicial como primer argumento) y `qwen-image`. Se usa un único sd-cli Vulkan compilado. Los nombres en `compresso-modelos --text` son las rutas que esperan los perfiles. Qwen Image requiere un peso, VAE y encoder compatibles; confirmar la variante exacta antes de renombrar o enlazar archivos. Wan 5B usa su VAE 2.2 y A14B usa los dos pesos high/low con VAE 2.1. La ISO no contiene los pesos ni arranca inferencia automáticamente.

## Estructura de esta rama

| Elemento | Punto de entrada |
|---|---|
| HAL FastRAM y Zswap | `/etc/compresso/memory.conf`, `compresso-perfil-ram list`, `compresso-fast-ram --status` |
| Exportación híbrida AVI | `compresso-avi` y el FFmpeg Vulkan compilado por CI |
| Inferencia | `sd-cli`, `compresso-generar` y el catálogo `compresso-modelos --text` |
| Imagen y pruebas | [GitHub Actions](https://github.com/hegonhernandez-pixel/CompressOS-HAL/actions/workflows/slitaz-workstation.yml) |

El [mapa de ramas](https://github.com/hegonhernandez-pixel/CompressOS-HAL/blob/main/README.md#mapa-de-ramas-y-entregables) enlaza Bare Metal, ArchISO, Fedora y la línea base física FastRAM.


## Escritorio Cocon

La sesión gráfica es Cocon (GTK3) sobre Openbox. El remaster instala el conjunto Cocon y comprueba una entrada de sesión en `/usr/share/xsessions`. El smoke test QEMU espera `COMPRESSOS_COCON_READY`, emitido cuando `cocon-panel` está activo. LXPanel/PCManFM quedan como compatibilidad, no como prueba de Cocon.

## Orquestador local de IA

El módulo `modules/ai-orchestrator` se instala como servicio BusyBox/SysV. `compresso-orchd` escucha en un socket Unix local y no inicia inferencia al arrancar. Acepta solo `status`, `prewarm`, `generate` y `transcode`; permite un trabajo GPU/postproceso a la vez.

- USB de modelos en solo lectura: `compresso-models-mount /dev/sdX1 /mnt/compresso-models`.
- Estado y precarga: `compresso-orch status`, `compresso-orch prewarm`.
- Imagen: `compresso-orch generate qwen-image -p "prompt" -o imagen.png`.
- Transcode: `compresso-orch transcode entrada.mp4 clip.avi`.

Configurar `/etc/compresso/orchestrator.conf` antes de precargar pesos. La ISO no contiene modelos; las salidas se guardan en `/home/compresso-output`. Para persistencia entre sesiones Live, usar la opción de /home persistente o instalar en disco. La precarga usa page cache recuperable por el kernel, no memoria bloqueada. El adaptador systemd del módulo es para Fedora; SliTaz usa init BusyBox.

**Validación pendiente en hardware:** USB real de modelos, permisos del usuario sobre el socket, inferencia Qwen y transcodificación con la GPU objetivo. No se garantiza el funcionamiento; se propone validar antes de implementar.


## Motor zVGA conectado al artefacto de CI

El remaster consume el artefacto `compressos-zvga-engine` del workflow de CompressOS-HAL y verifica `SHA256SUMS` antes de instalarlo. Incluye:

- `compresso-engine` y el paquete Python en `/usr/local/libexec/compresso`.
- `compresso-vulkan` con el loader, RADV ICD y dependencias empaquetadas bajo `/opt/compresso/engine/lib`.
- Shader `rle.spv`, header y `SOURCE_COMMIT` bajo `/usr/share/compresso/shaders`.

El backend CPU y el fallback automático se prueban con round-trip durante el remaster. El helper Vulkan se incluye con runtime aislado; el smoke test QEMU no demuestra aceleración real de la RX 6500 XT. La validación de Vulkan/RADV en hardware físico queda pendiente.
