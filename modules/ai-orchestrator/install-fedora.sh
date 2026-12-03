#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
[[ "$EUID" -eq 0 ]] || { echo "Ejecuta con sudo." >&2; exit 1; }
command -v dnf >/dev/null 2>&1 || { echo "Se requiere dnf." >&2; exit 1; }
dnf install -y python3 util-linux
install -d -m 0755 /usr/libexec/compresso /usr/local/bin /etc/compresso /var/log/compresso /var/lib/compresso/jobs /run/compresso /home/compresso-output
install -m 0755 "$ROOT/src/orchestratord.py" "$ROOT/src/cache_pages.py" /usr/libexec/compresso/
install -m 0755 "$ROOT/bin/compresso-orch" "$ROOT/bin/compresso-models-mount" /usr/local/bin/
install -m 0644 "$ROOT/systemd/compresso-orchd.service" /etc/systemd/system/
if [[ ! -e /etc/compresso/orchestrator.conf ]]; then
  install -m 0644 "$ROOT/config/orchestrator.conf" /etc/compresso/orchestrator.conf
fi
systemctl daemon-reload
echo "Instalación preparada; servicio no activado."
echo "Inicia con: systemctl start compresso-orchd.service"
if [[ "$#" -gt 0 ]] && [[ "$1" == "--enable" ]]; then
  systemctl enable --now compresso-orchd.service
fi
