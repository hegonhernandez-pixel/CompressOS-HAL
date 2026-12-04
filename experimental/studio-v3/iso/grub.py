"""Keep the stock language selector and a single live boot entry."""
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
if len(re.findall(r'^\s*linux\s+/boot/bzImage\s', body, re.M)) != 1:
    raise ValueError("Missing stock kernel command")
body, count = re.subn(r'^\s*initrd /boot/rootfs.gz\s*$', '\n\tinitrd /boot/rootfs.gz', body, flags=re.M)
if count != 1:
    raise ValueError("Unexpected stock initrd")
live = 'menuentry "CompressOS Studio V3 - Live" {' + body.rstrip() + '\n}\n'
language = 'menuentry "Idioma y teclado" {\n\tconfigfile /boot/grub/i18n.cfg\n}\n'
result = header + live + '\n' + language
if result.count('menuentry ') != 2 or len(re.findall(r'^\s*linux\s', result, re.M)) != 1:
    raise ValueError("Boot menu must contain exactly one live entry")
path.write_text(result)
