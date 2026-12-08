"""Capture an unchanged display image through a local QEMU monitor socket."""
import argparse
import json
from pathlib import Path
import socket


def response(stream):
    while True:
        line = stream.readline()
        if not line:
            raise RuntimeError("QEMU cerró la conexión QMP.")
        message = json.loads(line)
        if "event" not in message:
            return message


def command(stream, name, arguments=None):
    request = {"execute": name}
    if arguments is not None:
        request["arguments"] = arguments
    stream.write(json.dumps(request).encode() + b"\r\n")
    stream.flush()
    reply = response(stream)
    if "return" not in reply:
        detail = reply.get("error", {}).get("desc", "Respuesta no reconocida.")
        raise RuntimeError(f"{name}: {detail}")


def capture(address, output):
    target = output.resolve()
    partial = target.with_suffix(".partial.png")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(3)
            connection.connect(address)
            with connection.makefile("rwb") as stream:
                if "QMP" not in response(stream):
                    raise RuntimeError("QEMU no envió el saludo QMP.")
                command(stream, "qmp_capabilities")
                command(stream, "screendump", {"filename": str(partial), "format": "png"})
        with partial.open("rb") as image:
            if image.read(8) != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError("El monitor no produjo un archivo PNG.")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        capture(args.socket, args.output)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
