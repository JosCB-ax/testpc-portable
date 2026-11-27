# Arranca la sesión gráfica automáticamente en la primera consola
if [ -z "$DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
  exec startx -- -nolisten tcp >/dev/null 2>&1
fi
