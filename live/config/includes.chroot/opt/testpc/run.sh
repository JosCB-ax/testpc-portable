#!/bin/sh
# Arranca TestPC como administrador (para leer discos y sensores) dentro de la sesión gráfica
export TESTPC_LIVE=1 QT_QPA_PLATFORM=xcb
export PULSE_SERVER="unix:/run/user/$(id -u)/pulse/native"
xset s off -dpms 2>/dev/null
while true; do
  sudo -E /opt/testpc/venv/bin/python /opt/testpc/main.py
  # Si se cierra, se vuelve a abrir (para apagar: menú con clic derecho)
  sleep 1
done
