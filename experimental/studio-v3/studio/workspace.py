"""Persistent workspace for the local Studio interface."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

from .__main__ import asset, claim_scene_id, load
from .queue import Queue


DEFAULT_RENDER = {"width": 1280, "height": 720, "fps": 24, "codec": "av1"}
PROJECT_ID = re.compile(r"[a-f0-9]{32}")
MEDIA_FORMATS = {
    "png": "png_pipe", "jpg": "jpeg_pipe", "jpeg": "jpeg_pipe", "webp": "webp_pipe", "gif": "gif",
    "webm": "matroska,webm", "mkv": "matroska,webm", "mp4": "mov", "mov": "mov",
    "wav": "wav", "mp3": "mp3", "opus": "ogg", "ogg": "ogg", "flac": "flac", "m4a": "mov",
}


def write_atomic(path, contents):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        name = Path(temporary.name)
        try:
            temporary.write(contents)
            temporary.close()
            os.replace(name, path)
        finally:
            name.unlink(missing_ok=True)


def encode(document):
    return (json.dumps(document, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
VIDEO_EXTENSIONS = {"webm", "mkv", "mp4", "mov"}
MEDIA_NAME = re.compile(r"media/[a-f0-9]{64}\.([a-z0-9]+)")


def probe_tracks(path, extension):
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file",
             *(["-f", MEDIA_FORMATS[extension]] if extension in {"jpg", "jpeg", "png", "webp"} else []),
             "-format_whitelist", MEDIA_FORMATS[extension], "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=20, check=True,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        raise ValueError("No se pudo verificar el formato del archivo audiovisual") from error
    return set(result.stdout.splitlines())


def media_asset(folder, name, role, cache):
    match = MEDIA_NAME.fullmatch(name) if isinstance(name, str) else None
    if not match or match[1] not in MEDIA_FORMATS:
        raise ValueError("El recurso debe pertenecer al catálogo de medios del proyecto")
    extension = match[1]
    path = asset(folder, name)
    if path != folder / name:
        raise ValueError("No se permiten enlaces en recursos audiovisuales")
    if role in ("image", "sequence") and extension not in IMAGE_EXTENSIONS:
        raise ValueError("Los fotogramas requieren archivos de imagen")
    if role == "clip" and extension not in VIDEO_EXTENSIONS:
        raise ValueError("El clip requiere un contenedor de video")
    if name not in cache:
        cache[name] = probe_tracks(path, extension)
    if ("audio" if role == "audio" else "video") not in cache[name]:
        raise ValueError(f"El recurso no contiene la pista requerida: {role}")
    return path


def store_media(folder, extension, data):
    if extension not in MEDIA_FORMATS or not data:
        raise ValueError("Selecciona un archivo audiovisual compatible")
    # Each asset is immutable so queued jobs retain their original media.
    name = f"media/{sha256(data).hexdigest()}.{extension}"
    path = folder / name
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=f".{extension}") as probe:
            probe.write(data)
            probe.flush()
            if not {"video", "audio"}.intersection(probe_tracks(probe.name, extension)):
                raise ValueError("El archivo no contiene una pista audiovisual")
        write_atomic(path, data)
    return name


class Workspace:
    def __init__(self, folder):
        self.root = Path(folder).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        (self.root / "projects").mkdir(exist_ok=True)
        self.queue = Queue(self.root / "renders.sqlite")

    def folder(self, project_id):
        if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(project_id):
            raise ValueError("Identificador de proyecto inválido")
        directory = self.root / "projects" / project_id
        if not directory.is_dir():
            raise FileNotFoundError("Proyecto inexistente")
        return directory

    def projects(self):
        projects = []
        for path in sorted((self.root / "projects").glob("*/project.json")):
            project = json.loads(path.read_text())
            projects.append({"id": project["id"], "title": project["title"]})
        return projects

    def create(self):
        project_id = uuid.uuid4().hex
        folder = self.root / "projects" / project_id
        folder.mkdir(mode=0o700)
        (folder / "media").mkdir()
        project = {"id": project_id, "schema_version": 1, "title": "Proyecto nuevo",
                   "synopsis": "", "scenes": [], "revision": 0}
        write_atomic(folder / "project.json", encode(project))
        return project

    def import_v3(self, source):
        source = Path(source).resolve(strict=True)
        project = json.loads(source.read_text())
        if not isinstance(project, dict) or type(project.get("schema_version")) is not int or project["schema_version"] != 1:
            raise ValueError("Se requiere un proyecto JSON v1")
        if not isinstance(project.get("scenes"), list):
            raise ValueError("El proyecto requiere una lista de escenas")
        project_id = uuid.uuid4().hex
        projects = self.root / "projects"
        with tempfile.TemporaryDirectory(dir=projects) as temporary:
            folder = Path(temporary) / project_id
            folder.mkdir(mode=0o700)
            (folder / "media").mkdir()
            copied = {}

            def import_media(value):
                if not value:
                    return value
                if value not in copied:
                    path = asset(source.parent, value)
                    if path.stat().st_size > 128 * 1024 * 1024:
                        raise ValueError(f"Recurso mayor a 128 MiB: {value}")
                    copied[value] = store_media(folder, path.suffix[1:].lower(), path.read_bytes())
                return copied[value]

            for scene in project["scenes"]:
                if not isinstance(scene, dict):
                    raise ValueError("Cada escena debe ser un objeto")
                for field in ("audio", "source_image"):
                    if field in scene:
                        scene[field] = import_media(scene[field])
                if "visual" in scene:
                    scene["visual"]["files"] = [import_media(name) for name in scene["visual"]["files"]]
                for frame in scene.get("keyframes", []):
                    if "image_path" in frame:
                        frame["image_path"] = import_media(frame["image_path"])
                layers = scene.get("motion", {}).get("parallax", {})
                for key in ("background_path", "character_path", "foreground_path"):
                    if key in layers:
                        layers[key] = import_media(layers[key])
            if project.get("id"):
                project["source_project_id"] = project["id"]
            project.update(id=project_id, revision=0)
            self.validate(folder, project)
            write_atomic(folder / "project.json", encode(project))
            os.rename(folder, projects / project_id)
        return project

    def read(self, project_id):
        return json.loads((self.folder(project_id) / "project.json").read_text())

    def save(self, project_id, project):
        current = self.read(project_id)
        if project.get("revision") != current["revision"]:
            raise ValueError("El proyecto cambió. Ábrelo de nuevo antes de guardar.")
        folder = self.folder(project_id)
        self.validate(folder, project)
        project.update(id=project_id, schema_version=1, revision=current["revision"] + 1)
        write_atomic(folder / "project.json", encode(project))
        return project

    def validate(self, folder, project):
        if not isinstance(project.get("title"), str) or not project["title"].strip():
            raise ValueError("Escribe un título para el proyecto")
        if not isinstance(project.get("scenes"), list):
            raise ValueError("Las escenas deben ser una lista")
        ids = set()
        media_cache = {}
        for scene in project["scenes"]:
            if not isinstance(scene, dict):
                raise ValueError("Cada escena debe ser un objeto")
            claim_scene_id(scene.get("id"), ids)
            if type(scene.get("duration_ms")) is not int or scene["duration_ms"] < 1:
                raise ValueError("Cada escena requiere una duración positiva")
            visual = scene.get("visual")
            if visual is None:
                scene.pop("visual", None)
                scene["status"] = "draft"
            else:
                if (not isinstance(visual, dict) or visual.get("kind") not in ("image", "clip", "sequence")
                        or not isinstance(visual.get("files"), list) or not visual["files"]
                        or (visual["kind"] != "sequence" and len(visual["files"]) != 1)):
                    raise ValueError("Selecciona un recurso visual válido")
                for filename in visual["files"]:
                    media_asset(folder, filename, visual["kind"], media_cache)
                if scene.get("status") == "draft":
                    scene.pop("status")
            if "audio" in scene:
                media_asset(folder, scene["audio"], "audio", media_cache)

    def add_media(self, project_id, extension, data):
        return store_media(self.folder(project_id), extension, data)

    def settings(self):
        path = self.root / "settings.json"
        return json.loads(path.read_text()) if path.is_file() else DEFAULT_RENDER.copy()

    def save_settings(self, data):
        values = {key: data.get(key) for key in DEFAULT_RENDER}
        for key, maximum in (("width", 4096), ("height", 4096), ("fps", 120)):
            value = values[key]
            if type(value) is not int or not 1 <= value <= maximum or (key != "fps" and value % 2):
                raise ValueError("Dimensiones pares hasta 4096 y FPS entre 1 y 120")
        if values["codec"] not in ("av1", "vp9"):
            raise ValueError("Selecciona AV1 o VP9")
        write_atomic(self.root / "settings.json", encode(values))
        return values

    def enqueue(self, project_id, scene_id=None):
        folder = self.folder(project_id)
        document = self.read(project_id)
        self.validate(folder, document)
        if scene_id is not None:
            document["scenes"] = [scene for scene in document["scenes"] if scene["id"] == scene_id]
        profile = self.settings()
        contents = encode(document)
        identity = sha256(contents + encode(profile)).hexdigest()
        snapshot = folder / f"render-{identity}.json"
        if not snapshot.exists():
            write_atomic(snapshot, contents)
        try:
            load(snapshot)
        except (ValueError, KeyError, TypeError):
            snapshot.unlink(missing_ok=True)
            raise
        output = folder / f"video-{identity}.webm"
        args = [str(snapshot), str(output)]
        for key, value in profile.items():
            args.extend([f"--{key}", str(value)])
        return {"id": self.queue.enqueue(args), "file": output.name}

    def jobs(self):
        jobs = self.queue.list(include_arguments=True)
        for job in jobs:
            arguments = json.loads(job.pop("args"))
            if len(arguments) < 2:
                continue
            output = Path(arguments[1])
            if output.parent.parent == self.root / "projects" and output.name.startswith("video-"):
                job["output"] = {"project": output.parent.name, "file": output.name}
        return jobs

    def library(self):
        path = self.root / "library.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def save_library_entry(self, entry):
        identifier = entry.get("id", "")
        if not isinstance(identifier, str) or not re.fullmatch(r"@[^\W\d]\w*", identifier):
            raise ValueError("El identificador debe comenzar con @ y una letra, por ejemplo @Ana")
        kind = entry.get("kind")
        name = entry.get("name", "")
        description = entry.get("description", "")
        if kind not in ("character", "environment") or not isinstance(name, str) or not name.strip() or not isinstance(description, str):
            raise ValueError("Completa el tipo, nombre y descripción")
        library = self.library()
        previous = library.get(identifier)
        if previous and previous["kind"] != kind:
            raise ValueError("El identificador ya pertenece a la otra biblioteca")
        library[identifier] = {"id": identifier, "kind": kind, "name": name, "description": description}
        write_atomic(self.root / "library.json", encode(library))
        return library

    def resolve(self, prompt):
        library = self.library()
        refs = list(dict.fromkeys(re.findall(r"(?<!\w)@[^\W\d]\w*", prompt)))
        return {"known": [library[ref] for ref in refs if ref in library],
                "unknown": [ref for ref in refs if ref not in library]}
