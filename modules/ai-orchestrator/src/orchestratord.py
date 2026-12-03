#!/usr/bin/env python3
"""Sequential, blocking Unix-socket job daemon for CompressOS local generation."""
from __future__ import annotations
import json, os, shutil, socket, socketserver, subprocess, time, tempfile, grp
from pathlib import Path

CONFIG = Path(os.environ.get("COMPRESSO_ORCH_CONFIG", "/etc/compresso/orchestrator.conf"))
DEFAULTS = {
 "SOCKET":"/run/compresso/orch.sock","SOCKET_GROUP":"video","LOG":"/var/log/compresso/orchestrator.log",
 "MODELS_MOUNT":"/mnt/compresso-models","MODELS_DIR":"/mnt/compresso-models",
 "OUTPUT_ROOT":"/mnt/compresso-output","GENERATOR":"/usr/local/bin/compresso-generar",
 "AVI_ENCODER":"/usr/local/bin/compresso-avi","CACHE_TOOL":"/usr/libexec/compresso/cache_pages.py",
 "PYTHON":"/usr/bin/python3","FFMPEG_THREADS":"6","FILTER_THREADS":"2",
 "MAX_RUNTIME_GENERATE":"7200","MAX_RUNTIME_TRANSCODE":"7200",
 "MIN_AVAILABLE_MIB":"768","MIN_SWAP_FREE_MIB":"256","PREWARM_COMMAND":"[]",
 "WARM_FILES":"","WARM_PERCENT":"12","GTT_USED_PATH":"/sys/class/drm/card0/device/mem_info_gtt_used",
 "MANAGE_SWAPPINESS":"false"
}
def load_config():
    values=DEFAULTS.copy()
    if CONFIG.exists():
        for raw in CONFIG.read_text().splitlines():
            line=raw.strip()
            if not line or line.startswith("#") or "=" not in line: continue
            key,value=line.split("=",1)
            if key in values: values[key]=value.strip()
    return values
CFG=load_config()\nPREWARM_PROCESS=None
def log(event, **fields):
    target=Path(CFG["LOG"]); target.parent.mkdir(parents=True,exist_ok=True)
    row={"ts":time.strftime("%Y-%m-%dT%H:%M:%S%z"),"event":event,**fields}
    line=json.dumps(row,ensure_ascii=False)
    try:
        if target.exists() and target.stat().st_size > 4*1024*1024:
            backup=target.with_suffix(target.suffix+".1")
            backup.unlink(missing_ok=True); target.replace(backup)
        with target.open("a",encoding="utf-8") as stream: stream.write(line+"\n")
    except OSError: print(line,flush=True)
def read_meminfo():
    result={}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key,_,value=line.partition(":"); bits=value.split()
            if bits: result[key]=int(bits[0])
    except OSError: pass
    return result
def gtt_used():
    try: return int(Path(CFG["GTT_USED_PATH"]).read_text().strip())
    except (OSError,ValueError): return None
def snapshot():
    m=read_meminfo()
    return {"mem_available_mib":m.get("MemAvailable",0)//1024,
            "cached_mib":m.get("Cached",0)//1024,
            "swap_total_mib":m.get("SwapTotal",0)//1024,
            "swap_free_mib":m.get("SwapFree",0)//1024,
            "gtt_used_bytes":gtt_used()}
def mount_entry(path):
    wanted=str(Path(path).resolve())
    for line in Path("/proc/mounts").read_text().splitlines():
        fields=line.split()
        if len(fields)>=4 and fields[1].replace("\\040"," ")==wanted: return fields
    return None
def ensure_models_mount():
    mount=mount_entry(CFG["MODELS_MOUNT"])
    if not mount: raise ValueError("La unidad de modelos no está montada en MODELS_MOUNT.")
    if "ro" not in set(mount[3].split(",")): raise ValueError("La unidad de modelos debe estar montada en solo lectura.")
    return mount
def safe_output(path):
    root=Path(CFG["OUTPUT_ROOT"]).resolve()
    candidate=Path(path)
    if not candidate.is_absolute(): candidate=root/candidate
    parent=candidate.parent.resolve()
    if parent!=root and root not in parent.parents: raise ValueError("La salida debe permanecer dentro de OUTPUT_ROOT.")
    parent.mkdir(parents=True,exist_ok=True)
    return parent/candidate.name
def priority_prefix(profile):
    args=[]; ionice=shutil.which("ionice"); nice=shutil.which("nice")
    if ionice: args += [ionice,"-c","2","-n","4"]
    if nice: args += [nice,"-n","10" if profile!="HYBRID_IMAGE" else "5"]
    return args
def run(argv, profile, timeout, env=None):
    before=snapshot(); started=time.monotonic()
    log("JOB_START",profile=profile,argv=argv,resources=before)
    proc=subprocess.Popen(priority_prefix(profile)+argv,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1,
        env={**os.environ,**(env or {})})
    tail=[]
    try:
        while proc.poll() is None:
            line=proc.stdout.readline()
            if line:
                tail.append(line.rstrip()[-500:]); tail=tail[-30:]
                log("PROCESS",profile=profile,line=line.rstrip()[-500:])
            if time.monotonic()-started>timeout:
                proc.terminate()
                try: proc.wait(timeout=8)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
                raise TimeoutError("El trabajo excedió su tiempo máximo.")
        code=proc.wait(); after=snapshot()
        log("JOB_END",profile=profile,exit_code=code,elapsed_s=round(time.monotonic()-started,2),
            resources_before=before,resources_after=after)
        if code: raise RuntimeError("Proceso terminó con código %s: %s"%(code," | ".join(tail[-8:])))
        return {"status":"OK","profile":profile,"elapsed_s":round(time.monotonic()-started,2),
                "resources_before":before,"resources_after":after,"log_tail":tail[-8:]}
    finally:
        if proc.poll() is None: proc.kill(); proc.wait()
def preflight():
    s=snapshot()
    if s["mem_available_mib"] < int(CFG["MIN_AVAILABLE_MIB"]): raise MemoryError("MemAvailable inferior al mínimo configurado.")
    if s["swap_total_mib"] and s["swap_free_mib"] < int(CFG["MIN_SWAP_FREE_MIB"]): raise MemoryError("SwapFree inferior al mínimo configurado; no se inicia inferencia.")
    return s
def do_prewarm():
    ensure_models_mount()
    files=[str(Path(CFG["MODELS_DIR"])/x.strip()) for x in CFG["WARM_FILES"].split(",") if x.strip()]
    report={"status":"OK","resources":snapshot(),"models_mount":CFG["MODELS_MOUNT"],"warm_files":[]}
    if files:
        result=subprocess.run([CFG["PYTHON"],CFG["CACHE_TOOL"],"--percent",CFG["WARM_PERCENT"],*files],
            check=True,capture_output=True,text=True,timeout=600)
        report["warm_files"]=json.loads(result.stdout)
    try:
        command=json.loads(CFG["PREWARM_COMMAND"])
        if command:
            if not isinstance(command,list) or not all(isinstance(x,str) for x in command): raise ValueError("PREWARM_COMMAND debe ser un array JSON.")
            if not Path(command[0]).is_absolute() or not Path(command[0]).is_file(): raise ValueError("El ejecutable PREWARM_COMMAND debe ser una ruta absoluta existente.")
            if PREWARM_PROCESS is None or PREWARM_PROCESS.poll() is not None:\n                PREWARM_PROCESS=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)\n                time.sleep(0.5)\n                if PREWARM_PROCESS.poll() is not None: raise RuntimeError("El intérprete terminó durante el prewarm.")\n            report["interpreter"]={"status":"running","pid":PREWARM_PROCESS.pid}
    except json.JSONDecodeError: raise ValueError("PREWARM_COMMAND no contiene JSON válido.")
    log("PREWARM",report=report)
    return report
def handle(request):
    if not isinstance(request,dict): raise ValueError("Solicitud JSON inválida.")
    action=request.get("action")
    if action=="status": return {"status":"OK","resources":snapshot(),"models_mount":CFG["MODELS_MOUNT"]}
    if action=="prewarm": return do_prewarm()
    if action=="generate":
        ensure_models_mount(); preflight()
        profile=request.get("profile")
        allowed=("qwen-image","sdxl-turbo-gguf","stable-diffusion","wan-1.3b-local","wan2.2-ti2v-5b","wan2.2-i2v-a14b")
        if profile not in allowed: raise ValueError("Perfil de generación no permitido.")
        args=request.get("args",[])
        if not isinstance(args,list) or not all(isinstance(x,str) for x in args): raise ValueError("args debe ser una lista de cadenas.")
        output=None
        for i,arg in enumerate(args[:-1]):
            if arg in ("-o","--output"): output=args[i+1]
        if not output: raise ValueError("La generación debe especificar -o RUTA.")
        out=safe_output(output); args=[str(out) if x==output else x for x in args]
        env={"COMPRESSO_MODELS_DIR":CFG["MODELS_DIR"],"COMPRESSO_FFMPEG_THREADS":CFG["FFMPEG_THREADS"],
             "COMPRESSO_FILTER_THREADS":CFG["FILTER_THREADS"]}
        return run([CFG["GENERATOR"],profile,*args],"HYBRID_IMAGE",int(CFG["MAX_RUNTIME_GENERATE"]),env)
    if action=="transcode":
        preflight(); source=request.get("input"); target=request.get("output")
        if not isinstance(source,str) or not Path(source).is_file(): raise ValueError("Archivo de entrada inexistente.")
        if not isinstance(target,str): raise ValueError("Falta ruta de salida.")
        out=safe_output(target)
        env={"COMPRESSO_FFMPEG_THREADS":CFG["FFMPEG_THREADS"],"COMPRESSO_FILTER_THREADS":CFG["FILTER_THREADS"]}
        return run([CFG["AVI_ENCODER"],source,str(out)],"FFMPEG_POST",int(CFG["MAX_RUNTIME_TRANSCODE"]),env)
    raise ValueError("Acción no permitida.")
class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            raw=self.rfile.readline(1024*1024+1)
            if len(raw)>1024*1024: raise ValueError("Solicitud demasiado grande.")
            result=handle(json.loads(raw))
            response={"ok":True,**result}
        except Exception as exc:
            log("JOB_ERROR",error=str(exc)); response={"ok":False,"error":str(exc)}
        self.wfile.write((json.dumps(response,ensure_ascii=False)+"\n").encode())
class Server(socketserver.UnixStreamServer):
    request_queue_size=1
    def server_bind(self):
        Path(self.server_address).parent.mkdir(parents=True,exist_ok=True)
        if Path(self.server_address).exists(): Path(self.server_address).unlink()
        super().server_bind(); os.chmod(self.server_address,0o660)\n        try: os.chown(self.server_address,0,grp.getgrnam(CFG["SOCKET_GROUP"]).gr_gid)\n        except KeyError: log("WARNING",message="Socket group missing; only root can connect",group=CFG["SOCKET_GROUP"])
def main():
    socket_path=CFG["SOCKET"]; server=Server(socket_path,Handler)
    log("READY",socket=socket_path,resources=snapshot())
    try: server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close(); Path(socket_path).unlink(missing_ok=True); log("STOP")
if __name__=="__main__": main()
