#!/bin/sh
# Construye la imagen TestPC Live (ISO arrancable desde USB). Se ejecuta en Debian trixie como root.
set -e
cd "$(dirname "$0")"
REPO=..
mkdir -p config/includes.chroot/opt/testpc
cp -r $REPO/testpc $REPO/main.py config/includes.chroot/opt/testpc/
grep -v pythonnet $REPO/requirements.txt > config/includes.chroot/opt/testpc/requirements.txt
lb config \
  --distribution trixie \
  --archive-areas "main contrib non-free non-free-firmware" \
  --binary-images iso-hybrid \
  --bootloaders "grub-efi syslinux" \
  --debian-installer none \
  --memtest none \
  --iso-application "TestPC Live" \
  --iso-volume "TESTPC_LIVE" \
  --iso-publisher "JosCB" \
  --bootappend-live "boot=live components quiet splash username=user locales=es_ES.UTF-8 keyboard-layouts=es timezone=Europe/Madrid"
# Arranque automático a los 5 segundos (sin tener que pulsar Intro en el menú)
for d in isolinux syslinux_common grub-pc; do
  if [ -d /usr/share/live/build/bootloaders/$d ] && [ ! -d config/bootloaders/$d ]; then
    mkdir -p config/bootloaders
    cp -r /usr/share/live/build/bootloaders/$d config/bootloaders/
  fi
done
find config/bootloaders -name '*.cfg' -exec sed -i 's/^timeout 0$/timeout 50/' {} +
if [ -f config/bootloaders/grub-pc/config.cfg ]; then
  if grep -q 'set timeout' config/bootloaders/grub-pc/config.cfg; then
    sed -i 's/set timeout=.*/set timeout=5/' config/bootloaders/grub-pc/config.cfg
  else
    printf '\nset default=0\nset timeout=5\n' >> config/bootloaders/grub-pc/config.cfg
  fi
fi
grep -rn "timeout" config/bootloaders | head -20
lb build
ls -la *.iso
