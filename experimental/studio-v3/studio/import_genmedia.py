"""Convert local GenMedia project documents to Studio v1."""

import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
import tempfile

from .__main__ import asset, claim_scene_id


def project_fields(source):
    if not isinstance(source, dict):
        raise ValueError("Se requiere un objeto ProjectCreate")
    for field in ("id", "title"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            raise ValueError(f"El proyecto requiere {field}")
    scenes = source.get("scenes", [])
    if not isinstance(scenes, list):
        raise ValueError("scenes debe ser una lista")
    return scenes


def duration_ms(seconds):
    if type(seconds) not in (int, float):
        raise ValueError("duration_sec debe ser numérico")
    value = Decimal(str(seconds))
    if not value.is_finite() or not 1 <= value <= 120:
        raise ValueError("duration_sec debe estar entre 1 y 120")
    return int((value * 1000).to_integral_value(rounding=ROUND_HALF_UP))


def local_path(value, root, destination):
    if not isinstance(value, str):
        raise ValueError("El recurso debe ser una ruta local")
    if not value:
        return ""
    resolved = (root / value).resolve()
    if root not in resolved.parents or destination not in resolved.parents:
        raise ValueError(f"Recurso fuera del directorio permitido: {value}")
    relative = resolved.relative_to(destination)
    asset(destination, str(relative))
    return relative.as_posix()


def convert_scene(source, root, destination, ids):
    if not isinstance(source, dict):
        raise ValueError("Cada escena debe ser un objeto")
    identifier = source.get("id")
    claim_scene_id(identifier, ids)
    duration = duration_ms(source.get("duration_sec", 4))
    keyframes = source.get("keyframes", [])
    parallax = source.get("parallax", {})
    presets = source.get("selected_presets", {})
    if not isinstance(keyframes, list) or not all(isinstance(frame, dict) for frame in keyframes):
        raise ValueError(f"Fotogramas inválidos en {identifier}")
    if not isinstance(parallax, dict) or not isinstance(presets, dict):
        raise ValueError(f"Configuración de movimiento inválida en {identifier}")
    frames = []
    for frame in keyframes:
        frames.append({**frame, "image_path": local_path(frame.get("image_path", ""), root, destination)})
    layers = dict(parallax)
    for key in ("background_path", "character_path", "foreground_path"):
        if key in layers:
            layers[key] = local_path(layers[key], root, destination)
    scene = {
        **{name: source[name] for name in ("characters", "legacy") if name in source},
        "id": identifier,
        "duration_ms": duration,
        "keyframes": frames,
        "motion": {
            "animation_mode": source.get("animation_mode", "camera_on_image"),
            "parallax": layers,
            "selected_presets": presets,
            **source.get("motion_settings", {}),
        },
    }
    for old, new in (("title", "title"), ("narrative_beat", "narrative_beat"),
                     ("narration", "narration"), ("prompt_en", "visual_prompt")):
        if old in source:
            if not isinstance(source[old], str):
                raise ValueError(f"{old} debe ser texto en {identifier}")
            scene[new] = source[old]
    image = local_path(source.get("image_path", ""), root, destination)
    video = local_path(source.get("video_path", ""), root, destination)
    audio = local_path(source.get("audio_path", ""), root, destination)
    if audio:
        scene["audio"] = audio
    if video:
        scene["visual"] = {"kind": "clip", "files": [video]}
        if image:
            scene["source_image"] = image
    elif image:
        scene["visual"] = {"kind": "image", "files": [image]}
    else:
        scene["status"] = "draft"
    return scene


def read_project(source, project_id):
    if project_id is None:
        return json.loads(source.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as connection:
        row = connection.execute(
            "SELECT data_json FROM projects WHERE id = ?", (project_id,),
        ).fetchone()
    if row is None:
        raise ValueError(f"Proyecto inexistente en SQLite: {project_id}")
    return json.loads(row[0])


def import_project(source, output, asset_root=None, *, web=False, project_id=None):
    source = source.resolve(strict=True)
    root = asset_root.resolve(strict=True) if asset_root else source.parent
    destination = output.parent.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("El directorio de recursos debe ser una carpeta")
    project = read_project(source, project_id)
    if web:
        from .genmedia_web import normalize_web_project

        project = normalize_web_project(project)
    scenes = project_fields(project)
    ids = set()
    converted = {key: project[key] for key in ("id", "title", "synopsis", "aspect_ratio",
                                               "engine_mode", "commercial_mode") if key in project}
    converted["schema_version"] = 1
    converted["scenes"] = [convert_scene(scene, root, destination, ids) for scene in scenes]
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination) as temp:
        json.dump(converted, temp, ensure_ascii=False, allow_nan=False, indent=2)
        temp.write("\n")
        temp.flush()
        # Publish only a complete file. A concurrent import cannot replace it.
        os.link(temp.name, destination / output.name)
    return converted


def main():
    parser = argparse.ArgumentParser(description="Importar un proyecto de GenMedia")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--asset-root", type=Path)
    parser.add_argument("--format", choices=("python", "web"), default="python")
    parser.add_argument("--project-id", help="ID del proyecto cuando el origen es una base SQLite")
    args = parser.parse_args()
    try:
        project = import_project(
            args.source, args.output, args.asset_root,
            web=args.format == "web", project_id=args.project_id,
        )
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"Error: {error}\n")
    drafts = sum(scene.get("status") == "draft" for scene in project["scenes"])
    print(f"Importadas {len(project['scenes'])} escenas, {drafts} sin recurso visual")


if __name__ == "__main__":
    main()
