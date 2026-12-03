#!/usr/bin/env python3
"""Warm a bounded prefix of model files and report actual mincore residency."""
import argparse
import ctypes
import json
import mmap
import os
from pathlib import Path

libc = ctypes.CDLL(None, use_errno=True)
mincore = getattr(libc, "mincore", None)
if mincore is not None:
    mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    mincore.restype = ctypes.c_int

def inspect_file(path: Path, percent: float, budget_bytes: int, warm: bool = True):
    size = path.stat().st_size
    requested = min(size, max(0, int(size * percent / 100)), max(0, budget_bytes))
    if requested == 0:
        return {"path": str(path), "size_bytes": size, "requested_bytes": 0, "resident_bytes": 0}
    fd = os.open(path, os.O_RDONLY)
    try:
        if warm and hasattr(os, "posix_fadvise"):
            os.posix_fadvise(fd, 0, requested, getattr(os, "POSIX_FADV_WILLNEED", 3))
        offset = 0
        while warm and offset < requested:
            chunk = os.pread(fd, min(4 * 1024 * 1024, requested - offset), offset)
            if not chunk:
                break
            offset += len(chunk)
        page = mmap.PAGESIZE
        mm = mmap.mmap(fd, requested, access=mmap.ACCESS_COPY)
        try:
            if mincore is None:
                return {"path": str(path), "size_bytes": size, "requested_bytes": requested,
                        "resident_bytes": None, "measurement": "mincore unavailable"}
            pages = (requested + page - 1) // page
            vector = (ctypes.c_ubyte * pages)()
            address = ctypes.addressof(ctypes.c_char.from_buffer(mm))
            result = mincore(ctypes.c_void_p(address), ctypes.c_size_t(requested), vector)
            if result != 0:
                err = ctypes.get_errno()
                raise OSError(err, os.strerror(err))
            resident = min(sum(1 for value in vector if value & 1) * page, requested)
            return {"path": str(path), "size_bytes": size, "requested_bytes": requested,
                    "resident_bytes": resident,
                    "resident_percent_of_file": round(100 * resident / size, 2) if size else 0}
        finally:
            mm.close()
    finally:
        os.close(fd)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--percent", type=float, default=12)
    parser.add_argument("--budget-mib", type=int, default=256)
    parser.add_argument("--reserve-mib", type=int, default=1024)
    parser.add_argument("--inspect-only", action="store_true")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    if not 0 <= args.percent <= 100:
        parser.error("--percent debe estar entre 0 y 100")
    if args.budget_mib < 0 or args.reserve_mib < 0:
        parser.error("budget y reserve no pueden ser negativos")
    try:
        mem = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if value.split():
                mem[key] = int(value.split()[0])
        available = mem.get("MemAvailable", 0) * 1024
    except OSError:
        available = 0
    budget = min(args.budget_mib * 1024 * 1024,
                 max(0, available - args.reserve_mib * 1024 * 1024))
    remaining = budget
    reports = []
    for index, name in enumerate(args.files):
        path = Path(name).resolve(strict=True)
        if not path.is_file():
            raise SystemExit("No es archivo: " + str(path))
        share = remaining // max(1, len(args.files) - index)
        report = inspect_file(path, args.percent, share, not args.inspect_only)
        reports.append(report)
        remaining -= report["requested_bytes"]
    print(json.dumps({"budget_bytes": budget, "unused_budget_bytes": remaining,
                      "files": reports}, indent=2))
if __name__ == "__main__":
    main()
