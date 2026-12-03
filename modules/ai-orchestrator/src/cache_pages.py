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

def inspect_file(path: Path, percent: float, warm: bool = True):
    size = path.stat().st_size
    requested = min(size, max(0, int(size * percent / 100)))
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
        mapped_len = ((requested + page - 1) // page) * page
        mm = mmap.mmap(fd, mapped_len, access=mmap.ACCESS_COPY)
        try:
            if mincore is None:
                return {"path": str(path), "size_bytes": size, "requested_bytes": requested,
                        "resident_bytes": None, "measurement": "mincore unavailable"}
            pages = (mapped_len + page - 1) // page
            vector = (ctypes.c_ubyte * pages)()
            address = ctypes.addressof(ctypes.c_char.from_buffer(mm))
            result = mincore(ctypes.c_void_p(address), ctypes.c_size_t(mapped_len), vector)
            if result != 0:
                err = ctypes.get_errno()
                raise OSError(err, os.strerror(err))
            resident = sum(1 for value in vector if value & 1) * page
            resident = min(resident, requested)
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
    parser.add_argument("--inspect-only", action="store_true")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    if not 0 <= args.percent <= 100:
        parser.error("--percent debe estar entre 0 y 100")
    reports = []
    for name in args.files:
        path = Path(name).resolve(strict=True)
        if not path.is_file():
            raise SystemExit("No es archivo: " + str(path))
        reports.append(inspect_file(path, args.percent, not args.inspect_only))
    print(json.dumps(reports, indent=2))
if __name__ == "__main__":
    main()
