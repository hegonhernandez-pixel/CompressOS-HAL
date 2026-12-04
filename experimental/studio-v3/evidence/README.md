# Validación del menú corregido

Ventoy 1.1.18, imagen de disco virtual MBR con partición FAT32, arranque BIOS bajo QEMU TCG con 4096 MiB. Se completó el recorrido Ventoy → idioma → Live → kernel → servicios → render de Studio. El registro termina en STUDIO_V3_GUEST_OK.

Esta prueba local usa los recursos de la release anterior, reempaquetados con el menú corregido y un único initramfs. SHA-256 de la candidata local:
fa3d7c071e52bbd75a67aaad930a1294e3c04f7c6360f03efa4fc8c20eae1dee
La ISO de distribución se reconstruye por Actions desde los insumos fijados y se valida adicionalmente como CD BIOS y USB UEFI. La prueba física en la USB Ventoy del usuario queda pendiente.
