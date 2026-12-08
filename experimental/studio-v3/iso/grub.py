"""Preserve the default live entry and offer opt-in /home persistence."""
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text()
header, separator, entries = source.partition('menuentry ')
if not separator:
    raise ValueError("Missing stock live menu")
match = re.match(r'"SliTaz GNU/Linux[^"]*"\s*\{(.*?)^}', entries, re.M | re.S)
if match is None:
    raise ValueError("Missing or ambiguous stock live entry")
body = match[1]
kernel_lines = re.findall(r'^[ \t]*(linux[ \t]+/boot/bzImage[ \t]+[^\n]+)$', body, re.M)
if len(kernel_lines) != 1:
    raise ValueError("Missing stock kernel command")
body, count = re.subn(r'^\s*initrd /boot/rootfs.gz\s*$', '\n\tinitrd /boot/rootfs.gz', body, flags=re.M)
if count != 1:
    raise ValueError("Unexpected stock initrd")
live = 'menuentry "CompressOS Studio V3 - Live" {' + body.rstrip() + '\n}\n'
language = 'menuentry "Idioma y teclado" {\n\tconfigfile /boot/grub/i18n.cfg\n}\n'
kernel = kernel_lines[0]
if re.search(r'(?:^|\s)home=', kernel):
    raise ValueError("Default live entry already specifies a persistent home")
persistent = (
    'menuentry "CompressOS Studio V3 - Live con /home persistente" {\n'
    '\tinsmod read\n'
    '\techo "UUID de la particion para /home (sin UUID=):"\n'
    '\tread home_uuid\n'
    '\tif [ -n "$home_uuid" ]; then\n'
    '\t\tif search --no-floppy --fs-uuid --set=home_partition "$home_uuid"; then\n'
    f'\t\t\t{kernel} "home=$home_uuid"\n'
    '\t\t\tinitrd /boot/rootfs.gz\n'
    '\t\telse\n'
    '\t\t\techo "No se encontro la particion. No se inicia el modo persistente."\n'
    '\t\t\tsleep 5\n'
    '\t\tfi\n'
    '\tfi\n'
    '}\n'
)
result = header + live + '\n' + language + '\n' + persistent
if result.count('menuentry ') != 3 or len(re.findall(r'^\s*linux\s', result, re.M)) != 2:
    raise ValueError("Boot menu must contain the default live and persistent entries")
path.write_text(result)
