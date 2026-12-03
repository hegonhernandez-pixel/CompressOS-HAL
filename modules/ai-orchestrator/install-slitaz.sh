#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
[ "$(id -u)" -eq 0 ] || { echo "Ejecuta como root." >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "Falta Python 3." >&2; exit 1; }
install -d -m 0755 /usr/libexec/compresso /usr/local/bin /etc/compresso /var/log/compresso /var/lib/compresso/jobs /run/compresso /home/compresso-output
install -m 0755 "$ROOT/src/orchestratord.py" "$ROOT/src/cache_pages.py" /usr/libexec/compresso/
install -m 0755 "$ROOT/bin/compresso-orch" "$ROOT/bin/compresso-models-mount" /usr/local/bin/
install -m 0755 "$ROOT/init.d/compresso-orchd" /etc/init.d/compresso-orchd
if [ ! -e /etc/compresso/orchestrator.conf ]; then
  install -m 0644 "$ROOT/config/orchestrator.conf" /etc/compresso/orchestrator.conf
fi
echo "Instalación preparada. Revisa /etc/compresso/orchestrator.conf."
echo "Inicia con: /etc/init.d/compresso-orchd start"
