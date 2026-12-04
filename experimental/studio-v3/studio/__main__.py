"""Local assembly of versioned scene projects with system FFmpeg."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def asset(root, name):
    if not isinstance(name, str) or not name:
        raise ValueError("Cada recurso requiere una ruta de archivo")
    target = (root / name).resolve()
    if Path(name).is_absolute() or root not in target.parents or not target.is_file():
        raise ValueError(f"Recurso inválido: {name}")
    return target


def claim_scene_id(identifier, ids):
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", identifier) or identifier in ids:
        raise ValueError("Cada escena requiere un ID válido y único")
    ids.add(identifier)


def load(project):
    data = json.loads(project.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Se requiere schema_version 1")
    if not isinstance(data.get("title"), str) or not data["title"]:
        raise ValueError("Se requiere un título")
    if not isinstance(data.get("scenes"), list) or not data["scenes"]:
        raise ValueError("Se requiere al menos una escena")
    scenes = []
    ids = set()
    for scene in data["scenes"]:
        identifier = scene["id"]
        claim_scene_id(identifier, ids)
        if "visual" not in scene:
            raise ValueError(f"La escena {identifier} requiere un recurso visual para renderizar")
        duration = scene["duration_ms"]
        kind = scene["visual"]["kind"]
        files = scene["visual"]["files"]
        if type(duration) is not int or duration < 1:
            raise ValueError(f"Duración inválida en {identifier}")
        if kind not in {"image", "sequence", "clip"} or not isinstance(files, list) or not files:
            raise ValueError(f"Recurso visual inválido en {identifier}")
        if kind != "sequence" and len(files) != 1:
            raise ValueError(f"Se requiere un archivo visual en {identifier}")
        audio = asset(project.parent, scene["audio"]) if "audio" in scene else None
        scenes.append((duration / 1000, kind, [asset(project.parent, name) for name in files], audio))
    return scenes


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-filter_threads", "1", *map(str, args)], check=True)


def normalize(temp, index, duration, kind, files, audio, width, height, fps):
    inputs = ["-i", files[0]]
    if kind == "image":
        inputs = ["-loop", "1", "-framerate", fps, *inputs]
    if kind == "sequence":
        sequence = temp / f"frames-{index}"
        sequence.mkdir()
        for number, source in enumerate(files):
            ffmpeg("-i", source, "-frames:v", 1, "-vf",
                   f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                   f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2", sequence / f"{number:08d}.png")
        inputs = ["-framerate", f"{len(files) / duration:.9f}", "-i", sequence / "%08d.png"]
    audio_input = ["-i", audio] if audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    target = temp / f"scene-{index}.mkv"
    ffmpeg(*inputs, *audio_input, "-map", "0:v:0", "-map", "1:a:0",
           "-vf", f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease,"
                  f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration={duration}",
           "-af", "apad", "-t", duration, "-pix_fmt", "yuv420p", "-c:v", "ffv1",
           "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", target)
    return target


def render(project, output, codec, width, height, fps):
    scenes = load(project.resolve())
    if output.suffix.lower() != ".webm":
        raise ValueError("La salida requiere extensión .webm")
    if min(width, height, fps) < 1 or width % 2 or height % 2:
        raise ValueError("Se requieren dimensiones positivas pares y FPS positivos")
    output = output.absolute()
    if output.resolve() == project.resolve() or any(
        output.resolve() in files or output.resolve() == audio for _, _, files, audio in scenes
    ):
        raise ValueError("La salida coincide con un recurso de entrada")
    raw_bytes = sum(duration for duration, *_ in scenes) * (width * height * 1.5 * fps + 192000)
    frame_bytes = sum(len(files) * width * height * 4 for _, kind, files, _ in scenes if kind == "sequence")
    if shutil.disk_usage(output.parent).free < 2 * raw_bytes + frame_bytes + 64 * 1024**2:
        raise ValueError("Espacio insuficiente para los intermedios y la salida")
    with tempfile.TemporaryDirectory(prefix=".compressos-", dir=output.parent) as directory:
        temp = Path(directory)
        clips = [normalize(temp, index, *scene, width, height, fps) for index, scene in enumerate(scenes)]
        concat = temp / "scenes.txt"
        concat.write_text("".join(f"file '{clip.name}'\n" for clip in clips), encoding="utf-8")
        candidate = temp / "result.webm"
        encoder = ["libaom-av1", "-cpu-used", "6"] if codec == "av1" else ["libvpx-vp9", "-deadline", "good"]
        ffmpeg("-f", "concat", "-safe", "1", "-i", concat, "-c:v", *encoder,
               "-c:a", "libopus", candidate)
        probe = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                                         "-of", "json", candidate], text=True)
        metadata = json.loads(probe)
        streams = {(stream["codec_type"], stream["codec_name"]) for stream in metadata["streams"]}
        if streams != {("video", codec), ("audio", "opus")} or float(metadata["format"]["duration"]) <= 0:
            raise ValueError("El archivo generado no cumple el perfil de salida")
        os.replace(candidate, output)


def main():
    parser = argparse.ArgumentParser(description="Ensamblador local CompressOS Studio")
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--codec", choices=("av1", "vp9"), default="av1")
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--fps", type=int, required=True)
    args = parser.parse_args()
    try:
        render(args.project, args.output, args.codec, args.width, args.height, args.fps)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
