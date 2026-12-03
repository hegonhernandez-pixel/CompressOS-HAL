#!/usr/bin/env python3
"""Sequential, blocking Unix-socket job daemon for CompressOS local generation."""
import grp
import json
import os
import shutil
import socketserver
import subprocess
import tempfile
import time
import signal
import threading
import socket
from pathlib import Path

CONFIG = Path(os.environ.get("COMPRESSO_ORCH_CONFIG", "/etc/compresso/orchestrator.conf"))
DEFAULTS = {
    "SOCKET": "/run/compresso/orch.sock", "SOCKET_GROUP": "video",
    "LOG": "/var/log/compresso/orchestrator.log",
    "MODELS_MOUNT": "/mnt/compresso-models", "MODELS_DIR": "/mnt/compresso-models",
    "OUTPUT_ROOT": "/home/compresso-output",
    "GENERATOR": "/usr/local/bin/compresso-generar",
    "AVI_ENCODER": "/usr/local/bin/compresso-avi",
    "CACHE_TOOL": "/usr/libexec/compresso/cache_pages.py", "PYTHON": "/usr/bin/python3",
    "FFMPEG_THREADS": "6", "FILTER_THREADS": "2", "AVI_TMPDIR": "/home/compresso-output/.tmp", "PIN_FFMPEG": "false",
    "FFMPEG_CPUSET": "0-5", "GTT_TOTAL_PATH": "/sys/class/drm/card0/device/mem_info_gtt_total",
    "GTT_FALLBACK_PERCENT": "80", "MANAGE_SWAPPINESS": "false", "SWAPPINESS_ACTIVE": "10",
    "MAX_RUNTIME_GENERATE": "7200", "MAX_RUNTIME_TRANSCODE": "7200",
    "MIN_AVAILABLE_MIB": "768", "MIN_SWAP_FREE_MIB": "256",
    "PREWARM_COMMAND": "[]", "WARM_FILES": "", "WARM_PERCENT": "12",
    "WARM_BUDGET_MIB": "256", "WARM_RESERVE_MIB": "1024",
    "GTT_USED_PATH": "/sys/class/drm/card0/device/mem_info_gtt_used"
}
def load_config():
    values = DEFAULTS.copy()
    if CONFIG.exists():
        for raw in CONFIG.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key in values:
                values[key] = value.strip()
    return values
CFG = load_config()
PREWARM_PROCESS = None
ACTIVE_PROCESS = None
JOB_LOCK = threading.Lock()

def log(event, **fields):
    target = Path(CFG["LOG"])
    target.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event, **fields}, ensure_ascii=False)
    try:
        if target.exists() and target.stat().st_size > 4 * 1024 * 1024:
            backup = target.with_suffix(target.suffix + ".1")
            backup.unlink(missing_ok=True)
            target.replace(backup)
        with target.open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")
    except OSError:
        print(line, flush=True)

def meminfo():
    values = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if value.split():
                values[key] = int(value.split()[0])
    except OSError:
        pass
    return values

def snapshot():
    m = meminfo()
    try:
        gtt = int(Path(CFG["GTT_USED_PATH"]).read_text().strip())
    except (OSError, ValueError):
        gtt = None
    try:
        gtt_total = int(Path(CFG["GTT_TOTAL_PATH"]).read_text().strip())
    except (OSError, ValueError):
        gtt_total = None
    return {
        "mem_available_mib": m.get("MemAvailable", 0) // 1024,
        "cached_mib": m.get("Cached", 0) // 1024,
        "swap_total_mib": m.get("SwapTotal", 0) // 1024,
        "swap_free_mib": m.get("SwapFree", 0) // 1024,
        "gtt_used_bytes": gtt,
        "gtt_total_bytes": gtt_total,
        "gtt_used_percent": round(gtt * 100 / gtt_total, 2) if gtt is not None and gtt_total else None
    }

def ensure_models_mount():
    wanted = str(Path(CFG["MODELS_MOUNT"]).resolve())
    for line in Path("/proc/mounts").read_text().splitlines():
        fields = line.split()
        if len(fields) >= 4 and fields[1].replace("\\040", " ") == wanted:
            if "ro" not in fields[3].split(","):
                raise ValueError("La unidad de modelos debe estar montada en solo lectura.")
            return fields
    raise ValueError("La unidad de modelos no está montada en MODELS_MOUNT.")

def safe_output(value):
    root = Path(CFG["OUTPUT_ROOT"]).resolve()
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    parent = candidate.parent.resolve()
    if parent != root and root not in parent.parents:
        raise ValueError("La salida debe permanecer dentro de OUTPUT_ROOT.")
    if candidate.name in ("", ".", ".."):
        raise ValueError("Nombre de salida no válido.")
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / candidate.name
    if target.exists() or target.is_symlink():
        raise FileExistsError("La salida ya existe; no se sobrescribirá.")
    if not os.access(parent, os.W_OK):
        raise PermissionError("OUTPUT_ROOT no permite escritura.")
    return target

def preflight():
    values = snapshot()
    if values["mem_available_mib"] < int(CFG["MIN_AVAILABLE_MIB"]):
        raise MemoryError("MemAvailable inferior al mínimo configurado.")
    if values["swap_total_mib"] and values["swap_free_mib"] < int(CFG["MIN_SWAP_FREE_MIB"]):
        raise MemoryError("SwapFree inferior al mínimo configurado; no se inicia inferencia.")
    return values

def priority_prefix():
    args = []
    ionice = shutil.which("ionice")
    nice = shutil.which("nice")
    if ionice:
        args += [ionice, "-c", "2", "-n", "4"]
    if nice:
        args += [nice, "-n", "5"]
    return args

def terminate_process_group(proc):
    if proc is None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()

def run_job(argv, profile, timeout, extra_env=None):
    global ACTIVE_PROCESS
    before = snapshot()
    started = time.monotonic()
    swappiness_path = Path("/proc/sys/vm/swappiness")
    previous_swappiness = None
    proc = None
    if profile == "HYBRID_IMAGE" and CFG.get("MANAGE_SWAPPINESS", "false").lower() == "true":
        previous_swappiness = swappiness_path.read_text().strip()
        active_value = str(int(CFG.get("SWAPPINESS_ACTIVE", "10")))
        swappiness_path.write_text(active_value)
        log("SWAPPINESS", previous=previous_swappiness, active=active_value)
    try:
        log("JOB_START", profile=profile, argv=argv, resources=before)
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
            proc = subprocess.Popen(priority_prefix() + argv, stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=subprocess.STDOUT,
                                    text=True, close_fds=True, start_new_session=True,
                                    env={**os.environ, **(extra_env or {})})
            ACTIVE_PROCESS = proc
            try:
                code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                terminate_process_group(proc)
                raise TimeoutError("El trabajo excedió su tiempo máximo.")
            output.flush()
            output.seek(0, os.SEEK_END)
            size = output.tell()
            output.seek(max(0, size - 8192))
            tail = output.read().splitlines()[-12:]
        after = snapshot()
        for line in tail:
            log("PROCESS", profile=profile, line=line[-500:])
        log("JOB_END", profile=profile, exit_code=code,
            elapsed_s=round(time.monotonic() - started, 2),
            resources_before=before, resources_after=after)
        if code:
            raise RuntimeError("Proceso terminó con código %s: %s" % (code, " | ".join(tail[-8:])))
        return {"status": "OK", "profile": profile,
                "elapsed_s": round(time.monotonic() - started, 2),
                "resources_before": before, "resources_after": after, "log_tail": tail}
    finally:
        if proc is not None and proc.poll() is None:
            terminate_process_group(proc)
        ACTIVE_PROCESS = None
        if previous_swappiness is not None:
            swappiness_path.write_text(previous_swappiness)
            log("SWAPPINESS_RESTORED", value=previous_swappiness)

def do_prewarm():
    global PREWARM_PROCESS
    ensure_models_mount()
    files = [str(Path(CFG["MODELS_DIR"]) / x.strip())
             for x in CFG["WARM_FILES"].split(",") if x.strip()]
    before = snapshot()
    report = {"status": "OK", "resources_before": before,
              "models_mount": CFG["MODELS_MOUNT"], "warm_files": []}
    if files:
        result = subprocess.run(
            [CFG["PYTHON"], CFG["CACHE_TOOL"], "--percent", CFG["WARM_PERCENT"],
             "--budget-mib", CFG["WARM_BUDGET_MIB"], "--reserve-mib", CFG["WARM_RESERVE_MIB"], *files],
            check=True, capture_output=True, text=True, timeout=600)
        report["warm_files"] = json.loads(result.stdout)
    command = json.loads(CFG["PREWARM_COMMAND"])
    if command:
        if not isinstance(command, list) or not all(isinstance(x, str) for x in command):
            raise ValueError("PREWARM_COMMAND debe ser un array JSON de argumentos.")
        executable = Path(command[0])
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError("El ejecutable PREWARM_COMMAND debe ser una ruta absoluta existente.")
        if PREWARM_PROCESS is None or PREWARM_PROCESS.poll() is not None:
            PREWARM_PROCESS = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True)
            time.sleep(0.5)
            if PREWARM_PROCESS.poll() is not None:
                raise RuntimeError("El intérprete terminó durante el prewarm.")
        report["interpreter"] = {"status": "running", "pid": PREWARM_PROCESS.pid}
    report["resources_after"] = snapshot()
    report["cached_delta_mib"] = report["resources_after"]["cached_mib"] - before["cached_mib"]
    report["swap_free_delta_mib"] = report["resources_after"]["swap_free_mib"] - before["swap_free_mib"]
    log("PREWARM", report=report)
    return report

def handle(request):
    if not isinstance(request, dict):
        raise ValueError("Solicitud JSON inválida.")
    action = request.get("action")
    if action == "status":
        return {"status": "OK", "resources": snapshot(), "models_mount": CFG["MODELS_MOUNT"]}
    if action == "prewarm":
        return do_prewarm()
    if action == "generate":
        profile = request.get("profile")
        allowed = ("qwen-image", "sdxl-turbo-gguf", "stable-diffusion",
                   "wan-1.3b-local", "wan2.2-ti2v-5b", "wan2.2-i2v-a14b")
        if profile not in allowed:
            raise ValueError("Perfil de generación no permitido.")
        ensure_models_mount()
        preflight()
        args = request.get("args", [])
        if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
            raise ValueError("args debe ser una lista de cadenas.")
        output = None
        for i, arg in enumerate(args[:-1]):
            if arg in ("-o", "--output"):
                output = args[i + 1]
        if not output:
            raise ValueError("La generación debe especificar -o RUTA.")
        target = safe_output(output)
        args = [str(target) if item == output else item for item in args]
        env = {"COMPRESSO_MODELS_DIR": CFG["MODELS_DIR"],
               "COMPRESSO_FFMPEG_THREADS": CFG["FFMPEG_THREADS"],
               "COMPRESSO_FILTER_THREADS": CFG["FILTER_THREADS"]}
        return run_job([CFG["GENERATOR"], profile, *args], "HYBRID_IMAGE",
                       int(CFG["MAX_RUNTIME_GENERATE"]), env)
    if action == "transcode":
        preflight()
        source = request.get("input")
        output = request.get("output")
        if not isinstance(source, str) or not Path(source).is_file():
            raise ValueError("Archivo de entrada inexistente.")
        if not isinstance(output, str):
            raise ValueError("Falta ruta de salida.")
        target = safe_output(output)
        env = {"COMPRESSO_FFMPEG_THREADS": CFG["FFMPEG_THREADS"],
               "COMPRESSO_FILTER_THREADS": CFG["FILTER_THREADS"],
               "COMPRESSO_AVI_TMPDIR": CFG["AVI_TMPDIR"]}
        current_gtt = snapshot().get("gtt_used_percent")
        if current_gtt is not None and current_gtt >= float(CFG["GTT_FALLBACK_PERCENT"]):
            env["COMPRESSO_AVI_BACKEND"] = "cpu"
        command = [CFG["AVI_ENCODER"], source, str(target)]
        if CFG["PIN_FFMPEG"].lower() == "true":
            taskset = shutil.which("taskset")
            if not taskset:
                raise RuntimeError("PIN_FFMPEG=true pero taskset no está instalado.")
            command = [taskset, "-c", CFG["FFMPEG_CPUSET"], *command]
        return run_job(command, "FFMPEG_POST", int(CFG["MAX_RUNTIME_TRANSCODE"]), env)
    raise ValueError("Acción no permitida.")

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            raw = self.rfile.readline(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError("Solicitud demasiado grande.")
            request = json.loads(raw)
            if request.get("action") == "status":
                response = {"ok": True, **handle(request)}
            elif not JOB_LOCK.acquire(blocking=False):
                response = {"ok": False, "error": "BUSY: hay un trabajo activo; reintenta cuando termine."}
            else:
                try:
                    response = {"ok": True, **handle(request)}
                finally:
                    JOB_LOCK.release()
        except Exception as exc:
            log("JOB_ERROR", error=str(exc))
            response = {"ok": False, "error": str(exc)}
        self.wfile.write((json.dumps(response, ensure_ascii=False) + "\n").encode())

class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 8
    def server_bind(self):
        Path(self.server_address).parent.mkdir(parents=True, exist_ok=True)
        if Path(self.server_address).exists():
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                probe.connect(self.server_address)
                raise RuntimeError("El daemon ya está escuchando en " + self.server_address)
            except OSError:
                Path(self.server_address).unlink(missing_ok=True)
            finally:
                probe.close()
        super().server_bind()
        os.chmod(self.server_address, 0o660)
        try:
            os.chown(self.server_address, 0, grp.getgrnam(CFG["SOCKET_GROUP"]).gr_gid)
        except KeyError:
            log("WARNING", message="Socket group missing; only root can connect",
                group=CFG["SOCKET_GROUP"])

def main():
    global PREWARM_PROCESS, ACTIVE_PROCESS
    socket_path = CFG["SOCKET"]
    server = Server(socket_path, Handler)
    log("READY", socket=socket_path, resources=snapshot())
    def request_shutdown(*_):
        terminate_process_group(ACTIVE_PROCESS)
        terminate_process_group(PREWARM_PROCESS)
        threading.Thread(target=server.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        if PREWARM_PROCESS is not None and PREWARM_PROCESS.poll() is None:
            terminate_process_group(PREWARM_PROCESS)
        server.server_close()
        Path(socket_path).unlink(missing_ok=True)
        log("STOP")

if __name__ == "__main__":
    main()
