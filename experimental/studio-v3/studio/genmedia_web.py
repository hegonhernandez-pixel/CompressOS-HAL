"""Adapt GenMedia web StudioProject JSON fields for the local importer."""

from urllib.parse import unquote, urlsplit


def web_path(value):
    if not isinstance(value, str):
        raise ValueError("El recurso web debe tener una ruta de texto")
    url = urlsplit(value)
    if url.scheme or url.netloc or value.startswith("//"):
        raise ValueError("Copia el recurso remoto o embebido a un archivo local y actualiza su ruta")
    return unquote(url.path.lstrip("/"))


def normalize_web_scene(source):
    frames = source.get("keyframes", [])
    layers = source.get("parallax", {})
    references = source.get("characterRefs", [])
    if not isinstance(frames, list) or not all(isinstance(frame, dict) for frame in frames):
        raise ValueError("keyframes debe ser una lista de objetos")
    if not isinstance(layers, dict):
        raise ValueError("parallax debe ser un objeto")
    if not isinstance(references, list) or not all(isinstance(ref, str) and ref.strip("@") for ref in references):
        raise ValueError("characterRefs debe contener identificadores de texto")

    scene = {
        "id": source.get("id"),
        "title": source.get("title", ""),
        "narrative_beat": source.get("narrativeBeat", ""),
        "prompt_en": source.get("promptEn", ""),
        "narration": source.get("narration", ""),
        "duration_sec": source.get("durationSec"),
        "animation_mode": source.get("animationMode", "camera_on_image"),
        "selected_presets": source.get("selectedPresets", {}),
        "characters": ["@" + ref.lstrip("@") for ref in references],
        "legacy": {key: source[key] for key in ("negativePrompt", "subtitlesText") if key in source},
        "motion_settings": {key: source[key] for key in (
            "motionSpeed", "motion25dModel", "bodyAction", "transitionDurationSec", "autoSuggestedCameraId",
        ) if key in source},
        "image_path": web_path(source.get("imageUrl", "")),
        "audio_path": web_path(source.get("audioUrl", "")),
        "video_path": web_path(source.get("videoUrl", "")),
    }

    scene["keyframes"] = []
    for frame in frames:
        converted = {key: value for key, value in frame.items() if key != "imageUrl"}
        converted["image_path"] = web_path(frame.get("imageUrl", ""))
        scene["keyframes"].append(converted)

    layer_paths = {"backgroundUrl": "background_path", "characterUrl": "character_path",
                   "foregroundUrl": "foreground_path"}
    scene["parallax"] = {key: value for key, value in layers.items() if key not in layer_paths}
    for source_key, destination_key in layer_paths.items():
        if source_key in layers:
            scene["parallax"][destination_key] = web_path(layers[source_key])
    return scene


def normalize_web_project(project):
    if not isinstance(project, dict):
        raise ValueError("Se requiere un objeto StudioProject")
    scenes = project.get("scenes")
    if not isinstance(scenes, list) or not all(isinstance(scene, dict) for scene in scenes):
        raise ValueError("scenes debe ser una lista de objetos")
    for scene in scenes:
        if type(scene.get("orderIndex")) is not int or scene["orderIndex"] < 0:
            raise ValueError("Cada escena web requiere un orderIndex entero no negativo")
    ordered = sorted(scenes, key=lambda scene: scene["orderIndex"])
    return {
        "id": project.get("id"),
        "title": project.get("title"),
        "synopsis": project.get("synopsis", ""),
        "aspect_ratio": project.get("aspectRatio", "16:9"),
        "engine_mode": project.get("engineMode", "demo"),
        "commercial_mode": project.get("commercialMode", "local"),
        "scenes": [normalize_web_scene(scene) for scene in ordered],
    }
