# SliTaz Workstation x86_64

Base SliTaz Firefox Cooking oficial con Xorg, Openbox, LXPanel, LXTaz (sesión y archivos) y Firefox. El remaster incorpora ALSA, FFmpeg y sd-cli Vulkan con un entorno de bibliotecas propio, RADV y firmware Beige Goby. El menú «Modelos de imagen y video» muestra rutas y disponibilidad de los pesos. Los GGUF y safetensors son datos, con encoders y VAE del modelo que corresponda. No se incluyen pesos, shaders del HAL ni binarios del lanzador Bare Metal. El motor de inferencia sí incorpora los kernels internos de su backend Vulkan.

Ruta predeterminada de modelos: `/mnt/compresso-models`. Montar o copiar el directorio según corresponda. Para usar otra ubicación, definir `COMPRESSO_MODELS_DIR` antes de lanzar el catálogo o el motor desde la terminal. Guardar las salidas en una unidad externa para que sobrevivan a reinicios del LiveCD.

| Perfil | Motor y destino |
|---|---|
| wan-1.3b-local | `compresso-generar wan-1.3b-local -p "..." -o salida.avi`. Offload a CPU, 256×144, 9 fotogramas. El lanzador informa si ZRAM está desactivada. |
| wan-14b-external | I2V en otra máquina con los pesos, imagen inicial y memoria suficientes. |
| qwen-image | Perfil de prueba con Qwen2.5-VL encoder y VAE propio. Requiere un equipo con memoria suficiente. |
| stable-diffusion | Perfil SD Turbo, cuatro pasos por defecto. |

Para revisar las rutas exactas en el sistema Live, ejecutar `compresso-modelos --text`. Comando I2V para el equipo externo, con opciones verificables por `sd-cli --help` de ese equipo:

```sh
sd-cli --mode vid_gen \
  --diffusion-model models/wan2.1-i2v-14b-480p-Q4_K_M.gguf \
  --t5xxl models/umt5-xxl-encoder-Q4_K_M.gguf \
  --vae models/wan_2.1_vae.safetensors \
  --clip_vision models/clip_vision_h.safetensors \
  -i fotograma_base.png -p "Describe el movimiento" -o salida.avi
```

`RealESRGAN_x4plus.safetensors` es opcional. Aplicar el escalado tras la generación o con el flag que admita el motor concreto. Validar primero arranque, audio y escritorio. En la RX 6500 XT verificar RADV, estado de ZRAM e inferencia con una prueba pequeña antes de usar lotes.
