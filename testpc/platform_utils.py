"""Utilidades de sistema: PowerShell, permisos y rutas portables."""

import json
import os
import subprocess
import sys

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0  # CREATE_NO_WINDOW


def app_dir() -> str:
    """Carpeta donde está el programa (el .exe portable o el código fuente)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def reports_dir() -> str:
    """Carpeta 'Informes' junto al programa; si no se puede escribir (USB protegido), en Documentos."""
    for base in (app_dir(), os.path.join(os.path.expanduser("~"), "Documents")):
        path = os.path.join(base, "Informes")
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, ".probe")
            with open(probe, "w") as fh:
                fh.write("x")
            os.remove(probe)
            return path
        except OSError:
            continue
    return os.path.expanduser("~")


def is_admin() -> bool:
    try:
        if IS_WINDOWS:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return False


def run(cmd, timeout=60) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=_NO_WINDOW)
        for enc in ("utf-8", "cp850", "latin-1"):
            try:
                return out.stdout.decode(enc)
            except UnicodeDecodeError:
                continue
    except Exception:
        pass
    return ""


def ps_json(script: str, timeout=60):
    """Ejecuta PowerShell y devuelve el resultado de ConvertTo-Json como lista de dicts."""
    if not IS_WINDOWS:
        return []
    full = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "$ErrorActionPreference='SilentlyContinue';"
        f"$r = @({script}); if ($r.Count -gt 0) {{ $r | ConvertTo-Json -Depth 4 -Compress }}"
    )
    raw = run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-Command", full], timeout=timeout).strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    return data if isinstance(data, list) else []


def ps_value(script: str, timeout=30) -> str:
    if not IS_WINDOWS:
        return ""
    return run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=timeout).strip()


def read_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def fmt_bytes(n) -> str:
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "?"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
