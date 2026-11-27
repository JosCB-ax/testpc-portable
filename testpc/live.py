"""Funciones de la versión arrancable (TestPC Live, Linux): copiar informes a un pendrive y apagar."""

import json
import os
import shutil
import subprocess

from .platform_utils import reports_dir

IS_LIVE = bool(os.environ.get("TESTPC_LIVE"))
MOUNT = "/mnt/testpc-usb"


def usb_targets() -> list:
    """Particiones de pendrives o discos USB donde guardar (sin contar el propio USB de TestPC Live)."""
    try:
        out = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,RM,TRAN,FSTYPE,LABEL,SIZE,MOUNTPOINT,TYPE"],
                             capture_output=True, text=True, timeout=15).stdout
        tree = json.loads(out).get("blockdevices", [])
    except Exception:
        return []
    res = []
    for disk in tree:
        usb = disk.get("tran") == "usb" or str(disk.get("rm")) in ("1", "True", "true")
        for part in disk.get("children", []) or [disk]:
            if not usb or part.get("type") not in ("part", "disk"):
                continue
            if part.get("fstype") not in ("vfat", "exfat", "ntfs", "ext4", "ext3", "ext2"):
                continue
            if (part.get("label") or "").upper().startswith("TESTPC") or (part.get("mountpoint") or "").startswith("/run/live"):
                continue
            size = int(part.get("size") or 0) / 1024 ** 3
            res.append((part["path"], f'{part["path"]} · {part.get("label") or part.get("fstype")} · {size:.1f} GB'))
    return res


def copy_reports(device: str) -> str:
    os.makedirs(MOUNT, exist_ok=True)
    subprocess.run(["mount", device, MOUNT], check=True, timeout=60)
    try:
        dest = os.path.join(MOUNT, "TestPC-Informes")
        os.makedirs(dest, exist_ok=True)
        src = reports_dir()
        for name in os.listdir(src):
            p = os.path.join(src, name)
            if os.path.isfile(p):
                shutil.copy2(p, dest)
        subprocess.run(["sync"], timeout=120)
        return f"{device}: TestPC-Informes"
    finally:
        subprocess.run(["umount", MOUNT], timeout=60)


def poweroff():
    subprocess.Popen(["systemctl", "poweroff"])
