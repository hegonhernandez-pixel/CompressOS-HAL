# LiveCD, instalación y AVI

- **Live**: el menú predeterminado arranca en RAM. Usa «CompressOS Live con /home persistente» e introduce el UUID de una partición USB destinada a /home. Comprueba el UUID con `blkid`. En CD, la persistencia requiere otro dispositivo grabable.
- **Instalación**: abre Tazinst desde el escritorio y selecciona una partición preparada. Verifica el destino antes de instalar. El workflow comprueba la presencia del instalador, el arranque Live y los modos El Torito. La instalación en disco requiere una prueba independiente.
- **Memoria**: ZRAM en RAM, con LZ4 cuando esté disponible, hasta el 25% de RAM y máximo 4 GiB de capacidad lógica. Zswap queda apagado en el modo RAM-only. No se activa swap de disco automáticamente.
- **AVI**: `compresso-avi /ruta/usb/entrada.mp4 /ruta/usb/salida.avi`. Escribe el archivo intermedio en /dev/shm y copia la salida cuando termina. El 25% se aplica al número de hilos del códec (un hilo mínimo). VAAPI escala con la GPU cuando funciona. MPEG-4 y PCM se empaquetan en CPU. Usa clips que quepan en /dev/shm.
- **Utilidades**: Nano y L3afpad para TXT/SH, Python 3, Node.js, Xarchiver con ZIP/RAR, AbiWord para DOC, Firefox/MuPDF para PDF y GPicView para PNG. Monta una ISO en lectura con `mount -o loop,ro /ruta/archivo.iso /mnt/iso` como administrador sobre un punto vacío ya creado.
- **Alcance**: la prueba de CI del AVI usa CPU. VAAPI y RADV de la RX 6500 XT, la persistencia física y la instalación en disco tienen recorridos separados de prueba. El vigilante de IA mixta pertenece a otra entrega.
