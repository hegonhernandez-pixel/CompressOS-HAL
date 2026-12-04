# Cambios de la candidata V3

- Recuperación de sd-cli, FFmpeg y zVGA del run 47234658302. Su job livecd falló al resolver la ISO dentro de Ventoy.zip.
- Selección independiente del checkpoint bare-metal del run 47159847520. La ISO extraída tiene SHA-256 d2f06976b408c7f015815943c1edc142d187c485b9da73aba56d05651e4da262.
- Importación selectiva de MP3 y de cinco JPEG de ZIP anidados. El selector copia el recurso al proyecto. Se corrigió la detección de JPEG durante la carga.
- Lanzador compatible con Python 3.8 del checkpoint. El código, los contratos, el manifiesto de entradas y la receta están versionados. Las bases SQLite, cachés y configuraciones personales quedan fuera del paquete.
- Sustitución de la descarga de Drive y de la compilación Node por el servidor local de Studio V3. La construcción reutiliza el escritorio y el navegador del checkpoint.
- Verificación de compresión y descompresión zVGA desde local.sh antes de iniciar X. Registra el backend efectivo en /run/compresso/early-backend. La prueba del invitado envía una escena a la cola y descarga su WebM para comprobar VP9 y Opus.

- Tamaño final ajustado a la GPT de respaldo, con comprobación del volumen ISO9660 y del relleno antes del SHA-256.

- Corrección del menú reportado en hardware. Queda una entrada Live y el selector de idioma. Se eliminan auditoría, persistencia, recuperación, Web Boot y memtest del menú. Los parámetros del kernel Live proceden del checkpoint.
- La prueba de arranque falla inmediatamente si detecta Kernel panic, not syncing o VFS Unable to mount root. El panic físico reportado requiere su mensaje exacto para atribuir una causa.
- Ventoy recibe una ruta initrd única. Se concatenan los miembros gzip/cpio de base y Studio, formato admitido por el cargador initramfs de Linux. La validación física en Ventoy sigue pendiente.
