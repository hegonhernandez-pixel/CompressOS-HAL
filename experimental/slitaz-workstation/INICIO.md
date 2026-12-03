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

## Orquestador de generación bajo demanda

El módulo `modules/ai-orchestrator` se instala en la Workstation y arranca como un listener local de bajo consumo. No inicia inferencia al arrancar el escritorio. El socket Unix recibe solo acciones permitidas y procesa un trabajo cada vez.

- Montar la USB de modelos: `compresso-models-mount /dev/sdX1 /mnt/compresso-models`. El montaje usa `ro,noatime,nodiratime`.
- Revisar el estado: `compresso-orch status`.
- Precargar una fracción de los pesos y medir páginas residentes: `compresso-orch prewarm`.
- Generar: `compresso-orch generate qwen-image -p "prompt" -o imagen.png`.
- Transcodificar: `compresso-orch transcode entrada.mp4 clip.avi`.

Configurar `WARM_FILES`, `WARM_PERCENT`, `PREWARM_COMMAND` y `OUTPUT_ROOT` en `/etc/compresso/orchestrator.conf`. Las salidas van por defecto a `/home/compresso-output`, que debe estar en el almacenamiento persistente de la instalación. El intérprete residente solo se lanza cuando `PREWARM_COMMAND` contiene un array JSON de argumentos con ruta absoluta al ejecutable y el comando real del servidor local.

El demonio consulta MemAvailable, Cached, SwapFree y el uso GTT disponible en sysfs. La precarga usa page cache y mincore, sin mlock; la caché puede ser recuperada por el kernel. FFmpeg comienza con 6 hilos y 2 filter threads; el pinning CPU se habilita de forma opcional mediante `PIN_FFMPEG=true` y `FFMPEG_CPUSET=0-5`. Si el uso global de GTT ya supera el umbral configurado, el postproceso cambia a CPU. Este umbral es una política de fallback, no una cuota Vulkan por proceso.

SliTaz utiliza su init de BusyBox: `/etc/init.d/compresso-orchd start|stop|status`. La unidad systemd se proporciona para Fedora y otras distribuciones con systemd; no se instala ni se necesita systemd en SliTaz.

**No se garantiza el funcionamiento; se propone validar antes de implementar.** Primero probar status y prewarm, después una imagen pequeña, un clip corto y el ensamblado Remotion desde Psy Flow Studio.
