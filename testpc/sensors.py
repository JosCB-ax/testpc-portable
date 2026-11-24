"""Sensores de temperatura, ventiladores, voltajes y consumo mediante LibreHardwareMonitor.

LibreHardwareMonitorLib.dll (MPL 2.0) va en tools/lhm junto al programa y se carga con pythonnet.
Si no está disponible (otro sistema, sin permisos, antivirus...), se usan las fuentes básicas
de psutil y WMI, que dan bastante menos información.
"""

import os
import sys
import threading

import psutil

from .platform_utils import IS_WINDOWS, app_dir, is_admin, ps_json

_lock = threading.Lock()
_instance = None


class Sensors:
    def __init__(self):
        self.computer = None
        self.error = ""
        if not IS_WINDOWS:
            self.error = "LibreHardwareMonitor solo funciona en Windows"
            return
        if not is_admin():
            self.error = "Hacen falta permisos de administrador"
            return
        folder = os.path.join(app_dir(), "tools", "lhm")
        dll = os.path.join(folder, "LibreHardwareMonitorLib.dll")
        if not os.path.isfile(dll):
            self.error = "No se encuentra tools\\lhm\\LibreHardwareMonitorLib.dll"
            return
        try:
            from pythonnet import load
            try:
                load("netfx")
            except Exception:
                pass
            import clr  # noqa: F401  (pythonnet)
            if folder not in sys.path:
                sys.path.append(folder)
            for extra in ("HidSharp.dll",):
                p = os.path.join(folder, extra)
                if os.path.isfile(p):
                    clr.AddReference(p)
            clr.AddReference(dll)
            from LibreHardwareMonitor.Hardware import Computer  # type: ignore

            c = Computer()
            c.IsCpuEnabled = True
            c.IsGpuEnabled = True
            c.IsMotherboardEnabled = True
            c.IsStorageEnabled = True
            c.IsControllerEnabled = True
            c.IsMemoryEnabled = True
            c.Open()
            self.computer = c
        except Exception as e:  # noqa: BLE001
            self.error = f"{type(e).__name__}: {e}"
            self.computer = None

    @property
    def available(self) -> bool:
        return self.computer is not None

    def snapshot(self) -> list:
        """Lista de dicts: hw_type, hw, type, name, value."""
        out = []
        if not self.computer:
            return out
        with _lock:
            try:
                for hw in self.computer.Hardware:
                    hw.Update()
                    items = [hw] + list(hw.SubHardware)
                    for h in items:
                        if h is not hw:
                            h.Update()
                        for s in h.Sensors:
                            val = s.Value
                            if val is None:
                                continue
                            out.append({"hw_type": str(hw.HardwareType), "hw": str(h.Name), "type": str(s.SensorType),
                                        "name": str(s.Name), "value": float(val)})
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
        return out

    def close(self):
        if self.computer:
            try:
                self.computer.Close()
            except Exception:
                pass
            self.computer = None


def get() -> Sensors:
    global _instance
    with _lock:
        if _instance is None:
            _instance = Sensors()
    return _instance


# ---------------------------------------------------------------------------
# Lecturas resumidas
# ---------------------------------------------------------------------------

_CPU_TEMP_NAMES = ("cpu package", "core (tctl/tdie)", "tctl/tdie", "tdie", "tctl", "core max", "core average", "cpu")


def _pick(snap, hw_types, sensor_type, preferred):
    cands = [s for s in snap if s["type"] == sensor_type and any(h in s["hw_type"] for h in hw_types)]
    for pref in preferred:
        for s in cands:
            if s["name"].lower() == pref:
                return s["value"]
    for pref in preferred:
        for s in cands:
            if pref in s["name"].lower():
                return s["value"]
    vals = [s["value"] for s in cands if 0 < s["value"] < 130]
    return max(vals) if vals else None


def cpu_temp(snap=None):
    snap = snap if snap is not None else get().snapshot()
    v = _pick(snap, ("Cpu",), "Temperature", _CPU_TEMP_NAMES)
    if v:
        return v
    try:
        temps = psutil.sensors_temperatures()
        vals = [x.current for k, lst in temps.items() for x in lst
                if k in ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz") and x.current]
        if vals:
            return max(vals)
    except Exception:
        pass
    if IS_WINDOWS and snap == []:
        rows = ps_json("Get-CimInstance -Namespace root\\wmi MSAcpi_ThermalZoneTemperature | Select CurrentTemperature", 15)
        vals = [x["CurrentTemperature"] / 10 - 273.15 for x in rows if x.get("CurrentTemperature")]
        vals = [v for v in vals if 15 < v < 120]
        if vals:
            return max(vals)
    return None


def gpu_temp(snap=None):
    snap = snap if snap is not None else get().snapshot()
    return _pick(snap, ("Gpu",), "Temperature", ("gpu core", "gpu hot spot", "core", "hot spot"))


def gpu_load(snap=None):
    snap = snap if snap is not None else get().snapshot()
    return _pick(snap, ("Gpu",), "Load", ("gpu core", "d3d 3d", "core"))


def fans(snap=None) -> list:
    snap = snap if snap is not None else get().snapshot()
    return [(f'{s["hw"]} · {s["name"]}', s["value"]) for s in snap if s["type"] == "Fan"]


def max_fan(snap=None):
    vals = [v for _, v in fans(snap)]
    return max(vals) if vals else None
