"""Remove writer padding beyond the hybrid ISO backup GPT."""
import struct
import sys
from pathlib import Path

image = Path(sys.argv[1])
with image.open("r+b") as stream:
    stream.seek(512)
    primary = stream.read(92)
    if primary[:8] != b"EFI PART":
        raise ValueError("Missing primary GPT")
    backup_lba = struct.unpack_from("<Q", primary, 32)[0]
    end = (backup_lba + 1) * 512
    stream.seek(16 * 2048)
    volume = stream.read(88)
    if volume[:7] != b"\x01CD001\x01" or struct.unpack_from("<I", volume, 80)[0] * 2048 != end:
        raise ValueError("ISO9660 and GPT disagree about image size")
    stream.seek(backup_lba * 512)
    backup = stream.read(512)
    if len(backup) != 512 or backup[:8] != b"EFI PART" or struct.unpack_from("<QQ", backup, 24) != (backup_lba, 1):
        raise ValueError("Invalid backup GPT")
    padding = image.stat().st_size - end
    if not 0 <= padding <= 1024 * 1024 or any(stream.read(padding)):
        raise ValueError("Unexpected data after backup GPT")
    stream.truncate(end)
