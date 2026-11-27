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
lb build
ls -la *.iso
