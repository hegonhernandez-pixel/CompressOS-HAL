# CompressOS Studio V3 para SliTaz x86_64

La aplicación parte de compresso-studio-v3.zip, SHA-256 48422e2040749fd301f9f9818565729a296bc83a032af2e29ab0ba31a0504914. El menú Audio y video abre la sesión local en el puerto 8780. En una escena, Recursos de Ventoy permite elegir la pista MP3 y la imagen. Los proyectos se guardan en ~/.local/share/compressos-studio-v3. El modelo para inferencia se monta aparte.

## Reproducir

En Ubuntu 24.04 x86_64 instala xorriso, cpio, gzip, unzip, Python 3, qemu-system-x86 y ovmf. Descarga los seis insumos con el paso Fetch locked inputs de .github/workflows/slitaz-psy-appflow-studio.yml. Desde la raíz del repositorio ejecuta en un directorio de salida nuevo:

    bash experimental/studio-v3/iso/build.sh inputs dist
    bash experimental/studio-v3/iso/boot.sh dist/*.iso dist

El checkpoint 15753196525 conserva el kernel, initramfs y arranque híbrido. GRUB ofrece una sola entrada Live y el selector de idioma. Carga un archivo initramfs con la base, Studio, los motores y los medios. El render de Studio usa FFmpeg con VP9, AV1 y Opus. El núcleo Vulkan se invoca con compresso-ffmpeg. El monitor de memoria y el orquestador provienen del checkpoint. El supervisor de sesión reinicia Studio si termina.

La CI publica la imagen tras arrancar el mismo archivo como CD BIOS y USB UEFI, ejecutar los motores, consultar memoria y orquestador e importar y renderizar medios reales dentro del invitado. QEMU ejercita el backend disponible. La validación física de RADV en la RX 6500 XT y la instalación en NVMe requieren pruebas en el equipo.
