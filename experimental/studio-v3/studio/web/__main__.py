"""Start the local-only interface and its authenticated data endpoints."""

import argparse
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

from ..__main__ import asset
from ..workspace import Workspace


STATIC = Path(__file__).parent
MAX_MEDIA = 128 * 1024 * 1024


class LocalStudio(HTTPServer):
    def __init__(self, directory, port):
        self.workspace = Workspace(directory)
        self.token = secrets.token_urlsafe(32)
        self.worker = None
        super().__init__(("127.0.0.1", port), Handler)

    def start_worker(self):
        if self.worker is None or self.worker.poll() is not None:
            self.worker = subprocess.Popen(
                [sys.executable, "-m", "studio.queue", str(self.workspace.queue.database), "run"],
                start_new_session=True,
            )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def dispatch(self):
        try:
            self.route()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except FileNotFoundError:
            self.reply(404, {"error": "No se encontró el proyecto o archivo"})
        except (ValueError, KeyError, TypeError) as error:
            self.reply(400, {"error": str(error)})
        except OSError:
            self.reply(500, {"error": "Error al leer o escribir en el espacio de Studio"})

    def route(self):
        expected_host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != expected_host:
            self.reply(403, {"error": "Host local requerido"})
            return
        path = urlsplit(self.path).path
        static = {"/": "index.html", "/studio.js": "studio.js", "/studio.css": "studio.css"}
        if self.command == "GET" and path in static:
            self.file(STATIC / static[path])
            return
        auth = self.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(auth, f"Bearer {self.server.token}".encode()):
            self.reply(401, {"error": "Abre la URL de sesión que aparece en la terminal"})
            return

        media = Path(os.environ.get("STUDIO_MEDIA", "/usr/share/studio-media"))
        workspace = self.server.workspace
        verb = self.command
        parts = path.strip("/").split("/")
        action = (verb, path)
        if action == ("GET", "/api/bundled"):
            self.reply(200, sorted(p.name for p in media.glob("*") if p.suffix.lower() in {".mp3", ".jpg", ".jpeg", ".png"}))
        elif verb == "POST" and len(parts) == 4 and parts[:2] == ["api", "projects"] and parts[3] == "bundled":
            name = self.body().get("name")
            if not isinstance(name, str) or Path(name).name != name:
                raise ValueError("Nombre de recurso inválido")
            source = asset(media, name)
            if source.suffix.lower() not in {".mp3", ".jpg", ".jpeg", ".png"}:
                raise ValueError("Formato de recurso inválido")
            self.reply(201, {"name": workspace.add_media(parts[2], source.suffix[1:].lower(), source.read_bytes())})
        elif action == ("GET", "/api/projects"):
            self.reply(200, workspace.projects())
        elif action == ("POST", "/api/projects"):
            self.reply(201, workspace.create())
        elif action == ("GET", "/api/profile"):
            self.reply(200, workspace.settings())
        elif action == ("POST", "/api/profile"):
            self.reply(200, workspace.save_settings(self.body()))
        elif action == ("GET", "/api/library"):
            self.reply(200, workspace.library())
        elif action == ("POST", "/api/library"):
            self.reply(200, workspace.save_library_entry(self.body()))
        elif action == ("POST", "/api/resolve"):
            prompt = self.body().get("prompt", "")
            if not isinstance(prompt, str):
                raise ValueError("El prompt debe ser texto")
            self.reply(200, workspace.resolve(prompt))
        elif action == ("GET", "/api/jobs"):
            self.reply(200, workspace.jobs())
        elif action == ("POST", "/api/jobs/run"):
            self.server.start_worker()
            self.reply(202, {})
        elif len(parts) == 4 and parts[:3] == ["api", "jobs", "cancel"] and verb == "POST":
            self.reply(200, {"cancelled": workspace.queue.cancel_pending(int(parts[3]))})
        elif len(parts) >= 3 and parts[:2] == ["api", "projects"]:
            self.project(workspace, parts[2], parts[3:])
        else:
            self.reply(404, {"error": "Ruta inexistente"})

    def project(self, workspace, project_id, route):
        action = (self.command, route)
        if action == ("GET", []):
            self.reply(200, workspace.read(project_id))
        elif action == ("POST", []):
            self.reply(200, workspace.save(project_id, self.body()))
        elif action == ("POST", ["render"]):
            self.reply(202, workspace.enqueue(project_id, self.body().get("scene_id")))
        elif self.command == "POST" and len(route) == 2 and route[0] == "media":
            self.reply(201, {"name": workspace.add_media(project_id, route[1], self.read_bytes(MAX_MEDIA))})
        elif self.command == "GET" and len(route) >= 2 and route[0] == "file":
            name = "/".join(route[1:])
            if not (name.startswith("media/") or name.startswith("video-") and name.endswith(".webm")):
                raise FileNotFoundError
            self.file(asset(workspace.folder(project_id), name), download=True)
        else:
            self.reply(404, {"error": "Ruta de proyecto inexistente"})

    def read_bytes(self, limit):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 <= size <= limit:
            raise ValueError("El archivo o la solicitud superan el límite permitido")
        data = self.rfile.read(size)
        if len(data) != size:
            raise ValueError("La solicitud llegó incompleta")
        return data

    def body(self):
        data = json.loads(self.read_bytes(2 * 1024 * 1024) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("Se requiere un objeto JSON")
        return data

    def headers_for(self, code, kind, size):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(size))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; media-src blob:; frame-ancestors 'none'")

    def reply(self, code, data):
        payload = json.dumps(data, ensure_ascii=False).encode()
        self.headers_for(code, "application/json; charset=utf-8", len(payload))
        self.end_headers()
        self.wfile.write(payload)

    def file(self, path, download=False):
        with path.open("rb") as file:
            kind = mimetypes.guess_type(path)[0] or "application/octet-stream"
            self.headers_for(200, kind, os.fstat(file.fileno()).st_size)
            if download:
                self.send_header("Content-Disposition", "attachment")
            self.end_headers()
            shutil.copyfileobj(file, self.wfile)

    def log_message(self, *_):
        pass


def main():
    parser = argparse.ArgumentParser(description="Interfaz local de CompressOS Studio V3")
    parser.add_argument("--data", type=Path, default=Path.home() / ".local/share/compressos-studio-v3")
    parser.add_argument("--port", type=int, default=8873)
    parser.add_argument("--incorporar", type=Path, metavar="PROYECTO_JSON",
                        help="Copia un proyecto V3 y sus medios al espacio antes de abrir Studio")
    options = parser.parse_args()
    if options.incorporar:
        try:
            project = Workspace(options.data).import_v3(options.incorporar)
        except (ValueError, KeyError, TypeError, OSError) as error:
            parser.exit(1, f"Error de importación: {error}\n")
        print(f"Proyecto incorporado: {project['title']} ({project['id']})", flush=True)
    with LocalStudio(options.data, options.port) as server:
        print(f"Abre http://127.0.0.1:{server.server_port}/#{server.token}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
