# CompressOS AI Orchestrator (SliTaz / Fedora)

Servicio ligero de ejecución secuencial para el stack local de generación. Se integra con los lanzadores existentes de SliTaz (compresso-generar, compresso-avi, sd-cli y FFmpeg) y mantiene separado el gestor de memoria HAL (modules/memory).

## Modelo operativo

- Un daemon Python escucha en un socket Unix local. El accept es bloqueante: sin polling ni sondeo periódico mientras está inactivo.
- Un único trabajo GPU/postproceso a la vez. El segundo trabajo recibe BUSY; no se acumula una cola RAM ilimitada.
- El socket acepta solo acciones conocidas: status, prewarm, generate y transcode. No recibe rutas de binarios ni comandos shell desde la UI.
- USB de modelos: montaje de solo lectura con ro,noatime,nodiratime; las salidas se guardan en almacenamiento persistente distinto.
- prewarm precarga una fracción configurable de los archivos de modelo en page cache, con presupuesto global (256 MiB por defecto) y reserva de RAM (1 GiB por defecto), y mide la residencia con mincore. No bloquea páginas con mlock: Linux puede recuperar la caché bajo presión. El informe compara Cached y SwapFree antes/después.
- El intérprete persistente es un comando opcional explícito. Configurarlo solo después de identificar el modelo y servidor CLI disponibles en el equipo.
- FFmpeg usa límites de hilos configurables. El límite GTT se observa mediante DRM; no se declara un porcentaje de GTT como cuota real de Vulkan.
- No se cambia vm.swappiness, swap ni sysfs por defecto. Si se activa MANAGE_SWAPPINESS=true, el daemon reduce vm.swappiness durante la generación de imagen y restaura el valor previo en finally. La memoria HAL existente conserva su responsabilidad sobre ZRAM/Zswap.

## Fases

1. Prewarm manual: montar la USB, ejecutar compresso-orch prewarm; revisar MemAvailable, Cached, SwapFree y páginas residentes de cada modelo.
2. Planificación: el modelo intérprete se puede mantener residente mediante PREWARM_COMMAND; la UI envía un JSON de intención validado.
3. Generación: compresso-generar PERFIL ... ejecuta un solo trabajo. Se registran memoria, swap, GTT y tiempos.
4. Postproceso: compresso-avi entrada salida.avi con COMPRESSO_FFMPEG_THREADS y COMPRESSO_FILTER_THREADS.
5. Liberación: termina el proceso de generación; se conservan solo los servicios de escucha y, si se configuró, el intérprete. Al terminar sd-cli, el kernel recupera la memoria privada del proceso; la caché de archivos de modelos permanece disponible para el siguiente trabajo.

## Requisitos SliTaz

Python 3, Node.js para la aplicación web, sd-cli y FFmpeg ya compilados por el workflow slitaz-workstation.yml. Para medir GTT se requiere el nodo DRM/sysfs del driver. ionice, nice y taskset son opcionales.

## Instalación SliTaz

    sudo mkdir -p /etc/compresso /var/log/compresso /var/lib/compresso/jobs /run/compresso
    sudo cp modules/ai-orchestrator/config/orchestrator.conf /etc/compresso/orchestrator.conf
    sudo cp modules/ai-orchestrator/bin/compresso-orch /usr/local/bin/compresso-orch
    sudo cp modules/ai-orchestrator/src/orchestratord.py /usr/libexec/compresso/orchestratord.py
    sudo cp modules/ai-orchestrator/src/cache_pages.py /usr/libexec/compresso/cache_pages.py
    sudo cp modules/ai-orchestrator/init.d/compresso-orchd /etc/init.d/compresso-orchd
    sudo chmod 755 /usr/local/bin/compresso-orch /usr/libexec/compresso/orchestratord.py /usr/libexec/compresso/cache_pages.py /etc/init.d/compresso-orchd
    sudo /etc/init.d/compresso-orchd start

Ajusta MODELS_MOUNT, OUTPUT_ROOT, WARM_FILES y los nombres de pesos reales antes de prewarm. WARM_PERCENT define la fracción por archivo; WARM_BUDGET_MIB limita el total y WARM_RESERVE_MIB conserva RAM disponible para el escritorio. En SliTaz la gestión de servicios es init/BusyBox; no se requiere systemd.

## Montaje manual de modelos

    sudo mkdir -p /mnt/compresso-models
    sudo mount -o ro,noatime,nodiratime /dev/sdX1 /mnt/compresso-models
    mount | grep /mnt/compresso-models
    compresso-orch status
    compresso-orch prewarm
    free -m
    grep -E '^(Cached|MemAvailable|SwapFree):' /proc/meminfo

No copies las salidas a la USB de modelos. Configura OUTPUT_ROOT en una partición persistente. Para una memoria de 3 GiB de swap, el preflight consulta SwapFree y no modifica ni activa/desactiva ese swap.

## Pruebas iniciales

    python3 -m unittest discover -s modules/ai-orchestrator/tests -v
    sh -n modules/ai-orchestrator/init.d/compresso-orchd
    python3 -m py_compile modules/ai-orchestrator/src/*.py

Después de instalar, probar status, luego prewarm, una imagen pequeña, después un clip y finalmente Remotion desde la aplicación. El servicio no arranca inferencia al iniciar el escritorio.

## systemd (Fedora y distros systemd)

Copiar systemd/compresso-orchd.service a /etc/systemd/system/, adaptar usuario/grupos y rutas en /etc/compresso/orchestrator.conf, luego:

    sudo systemctl daemon-reload
    sudo systemctl start compresso-orchd.service
    sudo systemctl status compresso-orchd.service --no-pager
    sudo systemctl enable compresso-orchd.service
    journalctl -u compresso-orchd.service -f

Para detener y desactivar:

    sudo systemctl disable --now compresso-orchd.service

## Validación

No se garantiza el funcionamiento; se propone validar antes de implementar. Ejecutar las pruebas en el SliTaz persistente real, verificar la ruta del modelo, los argumentos de sd-cli --help, el driver Vulkan y el espacio persistente de salida antes de habilitar el arranque automático.

## Intérprete residente y swappiness

Ejemplo de configuración, ajustando ejecutable y peso a los binarios instalados:

    PREWARM_COMMAND=["/usr/local/bin/llama-server","--model","/mnt/compresso-models/TU_MODELO_TEXT.gguf","--host","127.0.0.1","--port","8088","--ctx-size","2048"]
    MANAGE_SWAPPINESS=true
    SWAPPINESS_ACTIVE=10

El comando se inicia al ejecutar prewarm y permanece residente mientras el daemon siga activo. Durante una generación de imagen, el daemon guarda el valor actual de /proc/sys/vm/swappiness, aplica el valor activo y lo restaura al terminar el trabajo. Deja MANAGE_SWAPPINESS=false si prefieres que la política de swap del sistema permanezca intacta.

Para revisar la precarga, compresso-orch prewarm devuelve bytes solicitados/residentes por archivo, Cached antes/después y SwapFree antes/después. Contrasta con free -m y /proc/meminfo; la caché es recuperable por el kernel y no equivale a memoria bloqueada.
