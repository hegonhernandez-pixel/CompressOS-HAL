# LiveCD, instalación y AVI

- **Live**: el menú predeterminado arranca en RAM. Usa «CompressOS Live con /home persistente» e introduce el UUID de una partición USB destinada a /home. Comprueba el UUID con `blkid`. En CD, la persistencia requiere otro dispositivo grabable.
- **Instalación**: abre Tazinst desde el escritorio y selecciona una partición preparada. Verifica el destino antes de instalar. El workflow comprueba la presencia del instalador, el arranque Live y los modos El Torito. La instalación en disco requiere una prueba independiente.
- **Memoria Live**: el arranque normal intenta activar FastRAM en ZRAM. `compresso-perfil-ram list` enumera FastRAM (`zram-fast`), Zswap (`zswap-first`) e híbrido experimental. `compresso-fast-ram --status` consulta el módulo. Para activar FastRAM manualmente en Live, ejecutar `compresso-fast-ram` como administrador con la configuración de fábrica. La sesión Live mantiene desactivado el swap en disco.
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


## SliTaz Bare Metal

La ISO Live x86_64 integra Xorg, Openbox, LXPanel, PCManFM, MPV, Mesa,
ALSA y wpa_supplicant. El arranque normal intenta activar FastRAM sin
habilitar swap en un disco físico. El menú de recuperación arranca en RAM
con nomodeset, sin AMDGPU/Radeon ni ZRAM. En ese perfil, compresso-avi usa CPU.

El shader SPIR-V, el fuente GLSL y sus sumas están en
`/usr/share/compresso/shaders`. Comprueba su integridad con
`cd /usr/share/compresso/shaders && sha256sum -c SHA256SUMS`.
El workflow verifica SPIR-V antes del remaster. Si se requiere regenerarlo,
usar `glslangValidator -V --target-env vulkan1.0 -o rle.spv rle.comp`
y `spirv-val --target-env vulkan1.0 rle.spv` en un equipo con esas herramientas.
