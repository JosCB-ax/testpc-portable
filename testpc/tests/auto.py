"""Pruebas automáticas (no necesitan que el usuario intervenga)."""

import json
import multiprocessing as mp
import os
import re
import shutil
import socket
import time
import urllib.request

import psutil

from .. import sensors, sysinfo
from ..i18n import tl
from ..platform_utils import IS_WINDOWS, app_dir, fmt_bytes, is_admin, ps_json, run
from . import cpuwork, diskio
from .base import FAIL, INFO, OK, SKIP, WARN, TestResult


class Ctx:
    def __init__(self, data, mode="quick", progress=None, cancelled=None):
        self.data = data
        self.mode = mode
        self.full = mode == "full"
        self._progress = progress
        self.cancelled = cancelled or (lambda: False)

    def progress(self, frac, text=""):
        if self._progress:
            self._progress(max(0.0, min(1.0, frac)), text)


# ---------------------------------------------------------------------------
# Discos
# ---------------------------------------------------------------------------

def _smartctl():
    for p in (os.path.join(app_dir(), "tools", "smartctl.exe" if IS_WINDOWS else "smartctl"),
              shutil.which("smartctl")):
        if p and os.path.isfile(p):
            return p
    return None


def _smartctl_report(r: TestResult, exe: str):
    try:
        scan = json.loads(run([exe, "--scan", "-j"], timeout=30) or "{}")
    except json.JSONDecodeError:
        return
    for dev in scan.get("devices", []):
        try:
            info = json.loads(run([exe, "-a", "-j", dev["name"]] + (["-d", dev["type"]] if dev.get("type") else []),
                                  timeout=60) or "{}")
        except json.JSONDecodeError:
            continue
        model = info.get("model_name") or dev["name"]
        passed = (info.get("smart_status") or {}).get("passed")
        if passed is False:
            r.problem(tl(f"{model}: el propio disco avisa de fallo inminente (SMART). Cámbialo.",
                         f"{model}: the drive itself reports imminent failure (SMART). Replace it."), FAIL)
        attrs = {a["id"]: a for a in (info.get("ata_smart_attributes") or {}).get("table", [])}
        names = {5: tl("sectores reasignados", "reallocated sectors"),
                 187: tl("errores no corregibles", "uncorrectable errors"),
                 197: tl("sectores pendientes", "pending sectors"),
                 198: tl("sectores irrecuperables", "offline uncorrectable sectors")}
        for aid, label in names.items():
            raw = ((attrs.get(aid) or {}).get("raw") or {}).get("value", 0)
            if raw:
                r.problem(f"{model}: {raw} {label}", FAIL if raw > 50 or aid in (197, 198) else WARN)
        nv = info.get("nvme_smart_health_information_log") or {}
        if nv.get("media_errors"):
            r.problem(tl(f"{model}: {nv['media_errors']} errores de soporte (NVMe)",
                         f"{model}: {nv['media_errors']} media errors (NVMe)"), FAIL)
        if nv.get("available_spare") is not None and nv.get("available_spare_threshold") is not None \
                and nv["available_spare"] <= nv["available_spare_threshold"]:
            r.problem(tl(f"{model}: reserva de celdas agotada", f"{model}: spare blocks exhausted"), FAIL)
        hours = (info.get("power_on_time") or {}).get("hours")
        temp = (info.get("temperature") or {}).get("current")
        r.add(f"smartctl · {model}: SMART {'OK' if passed else '?'}"
              + (tl(f" · {hours} h de uso", f" · {hours} power-on h") if hours else "")
              + (f" · {temp} °C" if temp else ""))


def test_disk_health(ctx: Ctx) -> TestResult:
    r = TestResult("disk_health")
    disks = sysinfo.disks(ctx.data)
    if not disks:
        r.status = SKIP
        r.add(tl("No se han podido leer los discos.", "Could not read the disks."))
        return r.finish()
    r.status = OK
    scores = []
    for d in disks:
        name = f'{d.get("Name")} ({fmt_bytes(d.get("Size"))})'
        s = 100
        health = (d.get("Health") or "").lower()
        line = f'{name}: {d.get("Media") or ""} {d.get("Bus") or ""}'
        if health:
            line += f' · {d.get("Health")}'
        if health and health not in ("healthy", "correcto", "en buen estado"):
            r.problem(tl(f"{name}: Windows marca el disco como «{d.get('Health')}».",
                         f"{name}: Windows reports the disk as \"{d.get('Health')}\"."), FAIL)
            s = 10
        wear = d.get("Wear")
        if wear is not None:
            line += tl(f" · desgaste {wear} %", f" · wear {wear} %")
            if wear >= 90:
                r.problem(tl(f"{name}: SSD casi agotado ({wear} % de desgaste).", f"{name}: SSD nearly worn out ({wear} % wear)."), FAIL)
                s = min(s, 20)
            elif wear >= 60:
                r.problem(tl(f"{name}: SSD con bastante desgaste ({wear} %).", f"{name}: SSD with significant wear ({wear} %)."), WARN)
                s = min(s, 65)
        hours = d.get("Hours")
        if hours:
            line += tl(f" · {hours} h encendido (~{hours / 24 / 365:.1f} años 24h)", f" · {hours} h powered on")
            if (d.get("Media") == "HDD") and hours > 35000:
                r.problem(tl(f"{name}: disco duro con muchas horas de uso ({hours} h).", f"{name}: hard drive with many hours ({hours} h)."), WARN)
                s = min(s, 70)
        temp = d.get("Temp")
        if temp:
            line += f" · {temp} °C"
            if temp >= 60:
                r.problem(tl(f"{name}: temperatura alta ({temp} °C).", f"{name}: high temperature ({temp} °C)."), WARN)
                s = min(s, 70)
        for key, label in (("ReadErr", tl("errores de lectura no corregidos", "uncorrected read errors")),
                           ("WriteErr", tl("errores de escritura no corregidos", "uncorrected write errors"))):
            if d.get(key):
                r.problem(f"{name}: {d[key]} {label}", FAIL if d[key] > 10 else WARN)
                s = min(s, 40)
        if d.get("Media") == "HDD" and (d.get("Bus") or "").upper() != "USB":
            line += tl(" · disco mecánico: un SSD haría el equipo mucho más rápido",
                       " · mechanical drive: an SSD would make it much faster")
        r.add(line)
        scores.append(s)
    for p in (ctx.data.get("win") or {}).get("predict", []):
        if p.get("PredictFailure"):
            r.problem(tl("Un disco avisa de fallo inminente (SMART).", "A disk predicts imminent failure (SMART)."), FAIL)
            scores.append(5)
    exe = _smartctl()
    if exe:
        _smartctl_report(r, exe)
    elif IS_WINDOWS and not any(d.get("Hours") is not None for d in disks):
        r.add(tl("Para más detalle (sectores dañados), ejecuta como administrador o copia smartctl.exe en la carpeta tools.",
                 "For more detail (bad sectors), run as administrator or put smartctl.exe in the tools folder."))
    r.score = min(scores) if scores else None
    if r.status == FAIL:
        r.score = min(r.score or 100, 20)
    return r.finish()


def _fixed_volumes(ctx: Ctx):
    """[(raíz, disco físico asociado o None)] de las unidades internas."""
    w = ctx.data.get("win")
    out = []
    if w:
        parts = {p.get("Letter"): p.get("DiskNumber") for p in w.get("parts", [])}
        disks = {str(d.get("Number")): d for d in w.get("disks", [])}
        for v in w.get("volumes", []):
            if v.get("DriveType") == 3 and v.get("Size"):
                letter = (v.get("DeviceID") or "")[:1]
                out.append((letter + ":\\", disks.get(str(parts.get(letter)))))
        if not out:
            out = [(os.environ.get("SystemDrive", "C:") + "\\", None)]
    else:
        out.append(("/", (sysinfo.disks(ctx.data) or [None])[0]))
    return out


# Umbrales de lectura secuencial (MB/s): (aviso, fallo)
_SPEED_LIMITS = {"NVME": (600, 150), "SSD": (200, 80), "HDD": (50, 20)}


def _disk_read_speed_live(ctx: Ctx, r: TestResult):
    """En TestPC Live no se escribe en los discos del equipo: solo se mide la lectura, directamente del disco."""
    size = (2048 if ctx.full else 512) * 1024 * 1024
    scores = []
    disks = [d for d in sysinfo.disks(ctx.data) if d.get("dev") and d.get("Bus") != "USB"]
    for i, d in enumerate(disks):
        try:
            f = diskio.RawIO(d["dev"])
            chunks = min(size, int(d.get("Size") or size)) // diskio.CHUNK
            t0 = time.perf_counter()
            for c in range(chunks):
                if ctx.cancelled():
                    break
                f.read_chunk()
                ctx.progress((i + c / chunks) / len(disks), d["Name"])
            speed = chunks * diskio.CHUNK / 1048576 / max(time.perf_counter() - t0, 1e-6)
            f.close()
        except OSError as e:
            r.add(f"{d['Name']}: {e}")
            continue
        kind = "NVME" if d.get("Bus") == "NVMe" else ("HDD" if d.get("Media") == "HDD" else "SSD")
        warn_lim, fail_lim = _SPEED_LIMITS[kind]
        r.add(tl(f"{d['Name']} ({kind}): lectura {speed:.0f} MB/s (solo lectura, no se escribe nada)",
                 f"{d['Name']} ({kind}): read {speed:.0f} MB/s (read-only, nothing is written)"))
        r.metrics[f"read_{d['dev']}"] = round(speed)
        if speed < fail_lim:
            r.problem(tl(f"{d['Name']}: muy lento para ser {kind}.", f"{d['Name']}: very slow for a {kind}."), FAIL)
            scores.append(25)
        elif speed < warn_lim:
            r.problem(tl(f"{d['Name']}: por debajo de lo normal.", f"{d['Name']}: below normal."), WARN)
            scores.append(65)
        else:
            scores.append(100)
    r.score = min(scores) if scores else None
    if not scores:
        r.status = SKIP
    return r.finish()


def test_disk_speed(ctx: Ctx) -> TestResult:
    r = TestResult("disk_speed", status=OK)
    if os.environ.get("TESTPC_LIVE"):
        return _disk_read_speed_live(ctx, r)
    size = 1024 if ctx.full else 256
    vols = _fixed_volumes(ctx)
    scores = []
    for idx, (root, disk) in enumerate(vols):
        if ctx.cancelled():
            break
        try:
            folder = diskio.writable_test_dir(root)
            free = shutil.disk_usage(folder).free
            mb = min(size, int(free / 1048576 * 0.5))
            if mb < 64:
                r.add(tl(f"{root}: sin espacio libre suficiente para la prueba.", f"{root}: not enough free space."))
                continue
            ctx.progress(idx / len(vols), root)
            res = diskio.seq_speed(folder, mb, lambda f: ctx.progress((idx + f) / len(vols), root), ctx.cancelled)
        except OSError as e:
            r.add(f"{root}: {e}")
            continue
        kind = "SSD"
        if disk:
            bus = (disk.get("Bus") or "").upper()
            kind = "NVME" if bus == "NVME" else ("HDD" if disk.get("Media") == "HDD" else "SSD")
        warn_lim, fail_lim = _SPEED_LIMITS[kind]
        cache_note = "" if res["direct"] else tl(" (lectura con caché, puede ser optimista)", " (cached read, may be optimistic)")
        name = disk.get("Name") if disk else root
        r.add(tl(f"{root} {name}: escritura {res['write']:.0f} MB/s · lectura {res['read']:.0f} MB/s · {res['mb']} MB{cache_note}",
                 f"{root} {name}: write {res['write']:.0f} MB/s · read {res['read']:.0f} MB/s · {res['mb']} MB{cache_note}"))
        r.metrics[f"read_{root}"] = round(res["read"])
        r.metrics[f"write_{root}"] = round(res["write"])
        slowest = min(res["read"], res["write"] * 1.5)
        if slowest < fail_lim:
            r.problem(tl(f"{root}: disco muy lento para ser {kind} ({slowest:.0f} MB/s).",
                         f"{root}: very slow for a {kind} ({slowest:.0f} MB/s)."), FAIL)
            scores.append(25)
        elif slowest < warn_lim:
            r.problem(tl(f"{root}: velocidad por debajo de lo normal para {kind}.",
                         f"{root}: below normal speed for {kind}."), WARN)
            scores.append(65)
        else:
            scores.append(100)
    if not scores:
        r.status = SKIP
    r.score = min(scores) if scores else None
    return r.finish()


def test_disk_surface(ctx: Ctx) -> TestResult:
    """Lee el disco físico entero, sin escribir nada, buscando sectores ilegibles o muy lentos."""
    r = TestResult("disk_surface", status=OK)
    if not is_admin():
        r.status = SKIP
        r.add(tl("Necesita permisos de administrador.", "Needs administrator rights."))
        return r.finish()
    targets = []
    for d in sysinfo.disks(ctx.data):
        if IS_WINDOWS:
            targets.append((rf"\\.\PhysicalDrive{d.get('Number')}", d))
        elif d.get("dev"):
            targets.append((d["dev"], d))
    for ti, (path, d) in enumerate(targets):
        total = int(d.get("Size") or 0)
        if not total:
            continue
        try:
            f = diskio.RawIO(path)
        except OSError as e:
            r.add(f"{path}: {e}")
            continue
        chunks = total // diskio.CHUNK
        bad = slow = 0
        t_start = time.perf_counter()
        for i in range(chunks):
            if ctx.cancelled():
                r.add(tl("Escaneo cancelado por el usuario.", "Scan cancelled by user."))
                break
            t0 = time.perf_counter()
            try:
                f.read_chunk()
            except OSError:
                bad += 1
                f.seek((i + 1) * diskio.CHUNK)
            if time.perf_counter() - t0 > 1.5:
                slow += 1
            if i % 25 == 0:
                done = i / max(chunks, 1)
                eta = (time.perf_counter() - t_start) / max(done, 1e-6) * (1 - done) / 60
                ctx.progress((ti + done) / len(targets), tl(f"{d.get('Name')}: {done:.0%} · quedan ~{eta:.0f} min",
                                                            f"{d.get('Name')}: {done:.0%} · ~{eta:.0f} min left"))
        f.close()
        r.add(tl(f"{d.get('Name')}: {bad} zonas ilegibles, {slow} zonas lentas (de {chunks} bloques de 4 MB)",
                 f"{d.get('Name')}: {bad} unreadable areas, {slow} slow areas (of {chunks} 4 MB blocks)"))
        if bad:
            r.problem(tl(f"{d.get('Name')}: hay zonas del disco que no se pueden leer.", f"{d.get('Name')}: some areas can't be read."), FAIL)
        elif slow > 5:
            r.problem(tl(f"{d.get('Name')}: zonas muy lentas, posible desgaste.", f"{d.get('Name')}: very slow areas, possible wear."), WARN)
    return r.finish()


# ---------------------------------------------------------------------------
# CPU
# ---------------------------------------------------------------------------

def _cpu_temp():
    return sensors.cpu_temp()


def _cpu_perf_pct():
    """% del rendimiento nominal al que va la CPU (detecta bajadas de frecuencia por calor)."""
    if IS_WINDOWS:
        rows = ps_json(r"(Get-Counter '\Processor Information(_Total)\% Processor Performance').CounterSamples | Select CookedValue", 20)
        if rows:
            return rows[0].get("CookedValue")
        return None
    try:
        f = psutil.cpu_freq()
        if f and f.max:
            return f.current * 100 / f.max
    except Exception:
        pass
    return None


def test_cpu(ctx: Ctx) -> TestResult:
    r = TestResult("cpu", status=OK)
    threads = psutil.cpu_count(logical=True) or 1
    single_s, multi_s = (10, 20) if ctx.full else (4, 8)
    stress_s = 600 if ctx.full else 45
    mp_ctx = mp.get_context("spawn")

    ctx.progress(0.02, tl("Rendimiento de un núcleo...", "Single-core performance..."))
    blocks, errors = cpuwork.work(single_s)
    single = blocks / single_s * 10
    ctx.progress(0.1, tl("Rendimiento de todos los núcleos...", "Multi-core performance..."))
    with mp_ctx.Pool(threads) as pool:
        res = pool.map(cpuwork.work, [multi_s] * threads)
    multi = sum(b for b, _ in res) / multi_s * 10
    errors += sum(e for _, e in res)
    r.metrics.update({"single": round(single), "multi": round(multi)})
    r.add(tl(f"Puntuación de un núcleo: {single:.0f} · todos los núcleos: {multi:.0f} ({threads} hilos)",
             f"Single-core score: {single:.0f} · multi-core: {multi:.0f} ({threads} threads)"))
    r.add(tl("Las puntuaciones se pueden comparar entre equipos probados con este programa.",
             "Scores can be compared between computers tested with this program."))

    # Estrés: todos los núcleos al 100 % mientras se vigilan temperatura y frecuencia
    ctx.progress(0.2, tl("Prueba de estrés...", "Stress test..."))
    temps, perfs, series = [], [], []
    sens = sensors.get()
    every = 2 if sens.available else 10
    t0_temp = _cpu_temp()
    fans_idle = sensors.fans() if sens.available else []
    fan_peak = {}
    with mp_ctx.Pool(threads) as pool:
        async_res = pool.map_async(cpuwork.work, [stress_s] * threads)
        start = time.time()
        last = -every
        while not async_res.ready():
            if ctx.cancelled():
                pool.terminate()
                r.add(tl("Estrés cancelado.", "Stress cancelled."))
                break
            el = time.time() - start
            ctx.progress(0.2 + 0.8 * min(el / stress_s, 1), tl(f"Estrés: {el:.0f}/{stress_s} s", f"Stress: {el:.0f}/{stress_s} s"))
            if el - last >= every:
                last = el
                snap = sens.snapshot() if sens.available else []
                tc = sensors.cpu_temp(snap)
                if tc:
                    temps.append(tc)
                for name, rpm in sensors.fans(snap):
                    fan_peak[name] = max(fan_peak.get(name, 0), rpm)
                series.append([round(el), round(tc, 1) if tc else None, sensors.max_fan(snap)])
                if el > 5 and int(el) % 10 < every:
                    pp = _cpu_perf_pct()
                    if pp:
                        perfs.append(pp)
            async_res.wait(1)
        else:
            errors += sum(e for _, e in async_res.get())
    r.metrics["series"] = series
    if errors:
        r.problem(tl(f"Errores de cálculo durante la prueba ({errors}): procesador o RAM inestables.",
                     f"Calculation errors during the test ({errors}): unstable CPU or RAM."), FAIL)
    if temps:
        tmax = max(temps)
        r.metrics["temp_max"] = round(tmax)
        r.add(tl(f"Temperatura: {t0_temp or temps[0]:.0f} °C en reposo → {tmax:.0f} °C máximo con carga",
                 f"Temperature: {t0_temp or temps[0]:.0f} °C idle → {tmax:.0f} °C max under load"))
        if tmax >= 97:
            r.problem(tl("Temperatura muy alta con carga: revisa ventilador y pasta térmica.",
                         "Very high temperature under load: check fan and thermal paste."), WARN)
        elif tmax >= 90:
            r.add(tl("Temperatura alta pero habitual en portátiles finos o procesadores potentes.",
                     "High temperature, but common in thin laptops or powerful CPUs."))
    else:
        r.add(tl("Este equipo no informa de la temperatura del procesador.", "This computer doesn't report CPU temperature."))
    if fan_peak:
        idle = dict(fans_idle)
        r.add(tl("Ventiladores (reposo → máximo con carga): ", "Fans (idle → max under load): ")
              + "; ".join(f"{n}: {idle.get(n, 0):.0f} → {v:.0f} rpm" for n, v in fan_peak.items()))
        if temps and max(temps) >= 80 and max(fan_peak.values()) < 200:
            r.problem(tl("El procesador se calienta y ningún ventilador gira: revisa el ventilador.",
                         "The CPU gets hot and no fan spins: check the fan."), FAIL)
    if perfs:
        pmin = min(perfs)
        r.add(tl(f"Rendimiento sostenido con carga: {pmin:.0f} % del nominal (mínimo)",
                 f"Sustained performance under load: {pmin:.0f} % of nominal (minimum)"))
        if pmin < 50:
            r.problem(tl("El procesador baja mucho de velocidad con carga (calor o batería/cargador).",
                         "The CPU slows down a lot under load (heat or battery/charger)."), WARN)
    return r.finish()


# ---------------------------------------------------------------------------
# RAM
# ---------------------------------------------------------------------------

def test_ram(ctx: Ctx) -> TestResult:
    import numpy as np

    r = TestResult("ram", status=OK)
    vm = psutil.virtual_memory()
    w = ctx.data.get("win") or {}
    modules = sum(int(m.get("Capacity") or 0) for m in w.get("ram", []))
    if modules:
        r.add(tl(f"Instalada: {fmt_bytes(modules)} · visible para el sistema: {fmt_bytes(vm.total)}",
                 f"Installed: {fmt_bytes(modules)} · visible to the system: {fmt_bytes(vm.total)}"))
        if vm.total < modules * 0.75:
            r.problem(tl("El sistema ve bastante menos RAM de la instalada (módulo dañado, gráfica integrada o Windows de 32 bits).",
                         "The system sees much less RAM than installed (faulty module, iGPU or 32-bit Windows)."), WARN)
    target = int(vm.available * (0.7 if ctx.full else 0.25))
    target = min(target, (24 if ctx.full else 2) * 1024 ** 3)
    chunk = 256 * 1024 * 1024
    n_chunks = max(1, target // chunk)
    elems = chunk // 8
    patterns = [0x0, 0xFFFFFFFFFFFFFFFF, 0xAAAAAAAAAAAAAAAA, 0x5555555555555555]
    if ctx.full:
        patterns += [0x0F0F0F0F0F0F0F0F, 0xF0F0F0F0F0F0F0F0, 0x0123456789ABCDEF]
    errors = 0
    blocks = []
    try:
        for i in range(n_chunks):
            blocks.append(np.empty(elems, dtype=np.uint64))
        total_steps = len(patterns) + 1
        for pi, pat in enumerate(patterns):
            for bi, b in enumerate(blocks):
                if ctx.cancelled():
                    raise InterruptedError
                b.fill(np.uint64(pat))
            for b in blocks:
                errors += int(np.count_nonzero(b != np.uint64(pat)))
            ctx.progress((pi + 1) / total_steps, tl(f"Patrón {pi + 1}/{len(patterns)}", f"Pattern {pi + 1}/{len(patterns)}"))
        # Patrón dependiente de la dirección: detecta errores de direccionamiento
        idx = np.arange(elems, dtype=np.uint64)
        for bi, b in enumerate(blocks):
            np.bitwise_xor(idx, np.uint64(bi * 0x9E3779B97F4A7C15 & 0xFFFFFFFFFFFFFFFF), out=b)
        for bi, b in enumerate(blocks):
            expected = np.bitwise_xor(idx, np.uint64(bi * 0x9E3779B97F4A7C15 & 0xFFFFFFFFFFFFFFFF))
            errors += int(np.count_nonzero(b != expected))
    except MemoryError:
        r.add(tl("No se pudo reservar toda la memoria prevista; se probó la que había disponible.",
                 "Could not reserve all planned memory; tested what was available."))
    except InterruptedError:
        r.add(tl("Prueba cancelada.", "Test cancelled."))
    tested = len(blocks) * chunk
    blocks.clear()
    r.metrics["tested_mb"] = tested // 1048576
    r.add(tl(f"Memoria comprobada: {fmt_bytes(tested)} con {len(patterns) + 1} patrones · errores: {errors}",
             f"Memory checked: {fmt_bytes(tested)} with {len(patterns) + 1} patterns · errors: {errors}"))
    if errors:
        r.problem(tl(f"Se han encontrado {errors} errores en la memoria RAM. Un módulo está dañado.",
                     f"{errors} RAM errors found. A module is faulty."), FAIL)
        r.score = 0
    if IS_WINDOWS:
        r.add(tl("Para una prueba a fondo antes de arrancar Windows: Diagnóstico de memoria de Windows (mdsched.exe).",
                 "For a deep test before Windows starts: Windows Memory Diagnostic (mdsched.exe)."))
    return r.finish()


# ---------------------------------------------------------------------------
# Batería
# ---------------------------------------------------------------------------

def test_battery(ctx: Ctx) -> TestResult:
    r = TestResult("battery")
    b = sysinfo.battery_info(ctx.data)
    laptop = sysinfo.is_laptop(ctx.data)
    if not b:
        if laptop:
            r.problem(tl("Es un portátil pero no se detecta batería (falta o está dañada).",
                         "It's a laptop but no battery is detected (missing or faulty)."), FAIL)
            r.score = 0
        else:
            r.status = SKIP
            r.add(tl("Equipo de sobremesa: sin batería.", "Desktop computer: no battery."))
        return r.finish()
    r.status = OK
    if b["health"] is None:
        r.status = WARN
        r.add(tl("No se ha podido leer la capacidad (ejecuta como administrador).",
                 "Capacity could not be read (run as administrator)."))
        r.score = 70
        return r.finish()
    h = b["health"]
    r.metrics["health"] = h
    r.add(tl(f"Salud: {h} % de la capacidad original ({b['full']} de {b['design']} mWh)",
             f"Health: {h} % of original capacity ({b['full']} of {b['design']} mWh)"))
    if b["cycles"]:
        r.add(tl(f"Ciclos de carga: {b['cycles']}", f"Charge cycles: {b['cycles']}"))
    if h < 60:
        r.problem(tl(f"Batería muy gastada ({h} %): conviene cambiarla.", f"Battery heavily worn ({h} %): replace it."), FAIL)
    elif h < 80:
        r.problem(tl(f"Batería algo gastada ({h} %): durará menos que nueva.", f"Battery somewhat worn ({h} %)."), WARN)
    r.score = max(0, min(100, (h - 40) * 100 / 50))
    return r.finish()


# ---------------------------------------------------------------------------
# Red
# ---------------------------------------------------------------------------

def test_network(ctx: Ctx) -> TestResult:
    r = TestResult("network", status=OK)
    w = ctx.data.get("win")
    wifi = eth = False
    if w:
        for n in w.get("net", []):
            desc = n.get("InterfaceDescription") or ""
            media = str(n.get("PhysicalMediaType") or "")
            is_wifi = "802.11" in media or re.search(r"wi-?fi|wireless|wlan|802\.11", desc, re.I)
            wifi = wifi or bool(is_wifi)
            eth = eth or not is_wifi
            r.add(f'{"Wi-Fi" if is_wifi else "Ethernet"}: {desc} · {n.get("Status")} {n.get("LinkSpeed") or ""}')
        bt = sysinfo.pnp_by_class(ctx.data, "Bluetooth")
        bt_bad = [d for d in bt if d.get("ConfigManagerErrorCode")]
        r.add(f"Bluetooth: {tl('sí', 'yes') if bt else tl('no detectado', 'not detected')}")
        if bt_bad:
            r.problem(tl("El Bluetooth tiene un error de controlador.", "Bluetooth has a driver error."), WARN)
    else:
        for name, st in psutil.net_if_stats().items():
            if name == "lo":
                continue
            is_wifi = name.startswith(("wl", "wifi"))
            wifi = wifi or is_wifi
            eth = eth or not is_wifi
            r.add(f'{name}: {"UP" if st.isup else "DOWN"} {st.speed or ""} Mb/s')
    if sysinfo.is_laptop(ctx.data) and not wifi:
        r.problem(tl("Portátil sin tarjeta wifi detectada.", "Laptop without a Wi-Fi card detected."), FAIL)
    if wifi and IS_WINDOWS:
        _wifi_signal(r)
    if w and sysinfo.pnp_by_class(ctx.data, "Bluetooth"):
        ctx.progress(0.1, tl("Buscando dispositivos Bluetooth...", "Scanning for Bluetooth devices..."))
        _bluetooth_scan(r, 10 if ctx.full else 6)
    # Conexión a Internet
    try:
        t0 = time.perf_counter()
        socket.create_connection(("1.1.1.1", 443), timeout=4).close()
        lat = (time.perf_counter() - t0) * 1000
        r.add(tl(f"Internet: conectado (latencia {lat:.0f} ms)", f"Internet: connected (latency {lat:.0f} ms)"))
        r.metrics["latency_ms"] = round(lat)
    except OSError:
        r.add(tl("Internet: sin conexión. Conéctate a una red para probar la velocidad.",
                 "Internet: not connected. Connect to a network to test speed."))
        return r.finish()
    size = 50_000_000 if ctx.full else 15_000_000
    try:
        ctx.progress(0.3, tl("Midiendo velocidad de descarga...", "Measuring download speed..."))
        t0 = time.perf_counter()
        got = 0
        with urllib.request.urlopen(f"https://speed.cloudflare.com/__down?bytes={size}", timeout=20) as resp:
            while True:
                block = resp.read(262144)
                if not block or ctx.cancelled():
                    break
                got += len(block)
                ctx.progress(0.3 + 0.7 * got / size)
        mbps = got * 8 / 1e6 / (time.perf_counter() - t0)
        r.metrics["download_mbps"] = round(mbps, 1)
        r.add(tl(f"Velocidad de descarga: {mbps:.0f} Mb/s (depende también de tu red)",
                 f"Download speed: {mbps:.0f} Mb/s (also depends on your network)"))
    except Exception as e:
        r.add(tl(f"No se pudo medir la velocidad: {e}", f"Speed could not be measured: {e}"))
    return r.finish()


# ---------------------------------------------------------------------------
# Lectores
# ---------------------------------------------------------------------------

def _optical_read(drive: str, limit=200 * 1024 * 1024):
    got = 0
    t0 = time.perf_counter()
    for root, _, files in os.walk(drive):
        for fn in files:
            try:
                with open(os.path.join(root, fn), "rb") as fh:
                    while got < limit:
                        b = fh.read(1024 * 1024)
                        if not b:
                            break
                        got += len(b)
            except OSError:
                return None
            if got >= limit:
                break
        if got >= limit:
            break
    el = time.perf_counter() - t0
    return (got / 1048576 / el) if got and el else None


def test_readers(ctx: Ctx) -> TestResult:
    r = TestResult("readers", status=OK)
    found = sysinfo.readers(ctx.data)
    if not found:
        r.status = INFO
        r.add(tl("No se ha detectado ningún lector (SD, DVD, tarjetas inteligentes o huella).",
                 "No readers detected (SD, DVD, smart card or fingerprint)."))
        return r.finish()
    for kind, name, ok in found:
        r.add(f"{kind}: {name} · {tl('funciona', 'working') if ok else tl('ERROR de controlador', 'DRIVER ERROR')}")
        if not ok:
            r.problem(tl(f"{kind} con error de controlador.", f"{kind} has a driver error."), WARN)
    for cd in (ctx.data.get("win") or {}).get("cdrom", []):
        if cd.get("MediaLoaded") and cd.get("Drive"):
            speed = _optical_read(cd["Drive"] + "\\")
            if speed:
                r.add(tl(f"Lectura del disco en {cd['Drive']}: {speed:.1f} MB/s", f"Disc read on {cd['Drive']}: {speed:.1f} MB/s"))
            else:
                r.problem(tl(f"No se pudo leer el disco de {cd['Drive']}.", f"Could not read the disc in {cd['Drive']}."), WARN)
        elif cd.get("Drive"):
            r.add(tl(f"Mete un CD/DVD en {cd['Drive']} y repite esta prueba para medir la lectura.",
                     f"Insert a CD/DVD in {cd['Drive']} and repeat this test to measure reading."))
    r.add(tl("Las tarjetas SD se prueban en «Puertos USB»: mete una tarjeta cuando lo pida.",
             "SD cards are tested in \"USB ports\": insert a card when asked."))
    return r.finish()


# ---------------------------------------------------------------------------
# Licencia, BIOS y bloqueos
# ---------------------------------------------------------------------------

def test_security(ctx: Ctx) -> TestResult:
    r = TestResult("security", status=OK)
    w = ctx.data.get("win")
    if not w:
        r.status = INFO
        r.add(tl("Comprobaciones de licencia y bloqueos disponibles solo en Windows.",
                 "License and lock checks are only available on Windows."))
        return r.finish()
    lic = w.get("license", [])
    licensed = any(x.get("LicenseStatus") == 1 for x in lic)
    if licensed:
        desc = next((x.get("Description") for x in lic if x.get("LicenseStatus") == 1), "")
        r.add(tl(f"Windows activado ({desc})", f"Windows activated ({desc})"))
    else:
        r.problem(tl("Windows no está activado.", "Windows is not activated."), WARN)
    r.add(tl("Clave de Windows grabada en la BIOS: ", "Windows key stored in BIOS: ")
          + (tl("sí (licencia original del equipo)", "yes (original license)") if w.get("oem_key") else "no"))
    cs = w.get("cs") or {}
    if cs.get("AdminPasswordStatus") == 1:
        r.problem(tl("La BIOS tiene contraseña de administrador: pide al vendedor que la quite.",
                     "The BIOS has an administrator password: ask the seller to remove it."), WARN)
    if cs.get("PowerOnPasswordStatus") == 1:
        r.problem(tl("Hay contraseña de encendido en la BIOS.", "There is a BIOS power-on password."), WARN)
    if cs.get("PartOfDomain"):
        r.problem(tl(f"El equipo pertenece a una empresa (dominio {cs.get('Domain')}). Podría bloquearse.",
                     f"The computer belongs to a company (domain {cs.get('Domain')}). It could get locked."), WARN)
    if w.get("mdm"):
        r.problem(tl("El equipo está inscrito en la gestión de una empresa (MDM/Intune). Puede bloquearse al reinstalar.",
                     "The computer is enrolled in company management (MDM/Intune). It may lock on reinstall."), FAIL)
    sb = w.get("secureboot")
    r.add("Secure Boot: " + ({True: tl("activado", "on"), False: tl("desactivado", "off")}.get(sb, tl("no disponible (BIOS antigua o sin permisos)", "not available"))))
    tpm = w.get("tpm") or {}
    if tpm:
        r.add(f"TPM {tpm.get('SpecVersion', '').split(',')[0]} · " + (tl("activo", "enabled") if tpm.get("IsEnabled_InitialValue") else tl("desactivado", "disabled")))
    elif is_admin():
        r.add(tl("TPM: no detectado (no podrá tener Windows 11 oficialmente)", "TPM: not detected (no official Windows 11)"))
    locked = [v.get("DriveLetter") for v in w.get("bitlocker", []) if v.get("ProtectionStatus") == 1]
    if locked:
        r.problem(tl(f"BitLocker activo en {', '.join(locked)}: asegúrate de tener la clave de recuperación.",
                     f"BitLocker on {', '.join(locked)}: make sure you have the recovery key."), WARN)
    _lock_checks(r, w)
    return r.finish()


def _lock_checks(r: TestResult, w: dict):
    """Autopilot, Azure AD, Absolute/Computrace y contraseñas de BIOS de Lenovo, HP y Dell."""
    ap = w.get("autopilot") or {}
    if ap.get("CloudAssignedTenantDomain") or ap.get("CloudAssignedTenantId"):
        dom = ap.get("CloudAssignedTenantDomain") or ap.get("CloudAssignedTenantId")
        r.problem(tl(f"Registrado en Windows Autopilot de una empresa ({dom}). Al reinstalar o restablecer Windows pedirá "
                     "una cuenta de esa empresa: el vendedor tiene que pedir que lo den de baja.",
                     f"Registered in a company's Windows Autopilot ({dom}). Resetting Windows will ask for that company's "
                     "account: the seller must have it deregistered."), FAIL)
    else:
        r.add(tl("Autopilot: no registrado en ninguna empresa.", "Autopilot: not registered to any company."))
    ds = w.get("dsreg") or ""

    def flag(key):
        m = re.search(rf"{key}\s*:\s*(\w+)", ds)
        return bool(m and m.group(1).upper() == "YES")

    if flag("AzureAdJoined"):
        tenant = re.search(r"TenantName\s*:\s*(.+)", ds)
        r.problem(tl(f"Unido a Azure AD / Entra ID de una empresa{(' (' + tenant.group(1).strip() + ')') if tenant else ''}: "
                     "puede que no puedas usar tu propia cuenta. Pide que lo quiten antes de comprarlo.",
                     f"Joined to a company's Azure AD / Entra ID{(' (' + tenant.group(1).strip() + ')') if tenant else ''}: "
                     "you may not be able to use your own account. Ask for it to be removed."), WARN)
    elif flag("WorkplaceJoined"):
        r.add(tl("Hay una cuenta de trabajo o colegio añadida en Windows.", "A work or school account is added in Windows."))
    for svc in w.get("absolute", []):
        r.problem(tl(f"Software antirrobo Absolute/Computrace activo ({svc.get('DisplayName') or svc.get('Name')}). "
                     "Si el equipo está denunciado como robado o pertenece a una empresa, pueden bloquearlo a distancia.",
                     f"Absolute/Computrace anti-theft software active ({svc.get('DisplayName') or svc.get('Name')}). "
                     "If the computer is reported stolen or belongs to a company, it can be locked remotely."), WARN)
    bios_pw = []
    for x in w.get("lenovo_pw", []):
        st = int(x.get("PasswordState") or 0)
        if st & 2:
            bios_pw.append(tl("supervisor (Lenovo)", "supervisor (Lenovo)"))
        if st & 1:
            bios_pw.append(tl("encendido (Lenovo)", "power-on (Lenovo)"))
        if st & 4:
            bios_pw.append(tl("disco duro (Lenovo)", "hard disk (Lenovo)"))
    for x in w.get("hp_pw", []) + [{"Name": d.get("NameId"), "IsSet": d.get("IsPasswordSet")} for d in w.get("dell_pw", [])]:
        if x.get("IsSet") in (1, True):
            bios_pw.append(str(x.get("Name")))
    if bios_pw:
        r.problem(tl(f"Contraseñas de BIOS puestas: {', '.join(bios_pw)}. Sin ellas no podrás cambiar la configuración "
                     "(y la de supervisor en portátiles de empresa suele ser imposible de quitar).",
                     f"BIOS passwords set: {', '.join(bios_pw)}. Without them you can't change settings "
                     "(and on business laptops the supervisor password is often impossible to remove)."), WARN)


# ---------------------------------------------------------------------------
# Piezas posiblemente cambiadas
# ---------------------------------------------------------------------------

_GENERIC_SERIAL = re.compile(r"^(|0+|none|n/?a|default string|to be filled.*|system serial number|oem|123456789|chassis serial number|not applicable)$", re.I)
_SELF_BUILT = re.compile(r"gigabyte|asus|asrock|micro-star|msi|biostar|evga|nzxt|to be filled|default string|system manufacturer", re.I)
_RETAIL_DISK = re.compile(r"\b(evo|qvo|mx500|bx500|p[1235]\b|a400|nv[123]\b|kc[23]000|sn5[0-9]0|sn7[0-9]0|sn8[0-9]0|wd ?(blue|green|red|black)|"
                          r"crucial|kingston|sandisk|lexar|patriot|pny|teamgroup|adata|xpg|verbatim|exceria|netac|hikvision|"
                          r"fanxiang|kingspec|silicon power|transcend|goodram|corsair|seagate barracuda|firecuda)\b", re.I)
_GENERIC_BATT = re.compile(r"^(|generic|oem|unknown|battery|notebook|default|li-?ion|smart battery|china)$", re.I)


def _year(text):
    m = re.search(r"(19|20)\d\d", str(text or ""))
    return int(m.group(0)) if m else None


def test_parts(ctx: Ctx) -> TestResult:
    r = TestResult("parts", status=OK)
    w = ctx.data.get("win")
    if not w:
        r.status = SKIP
        return r.finish()
    cs, bios, enc, board = (w.get(k) or {} for k in ("cs", "bios", "enc", "board"))
    maker = cs.get("Manufacturer") or ""
    if _SELF_BUILT.search(maker) and not sysinfo.is_laptop(ctx.data):
        r.status = INFO
        r.add(tl(f"PC montado por piezas ({maker} {cs.get('Model', '')}): no hay piezas «de fábrica» con las que comparar.",
                 f"Custom-built PC ({maker} {cs.get('Model', '')}): there are no factory parts to compare with."))
        return r.finish()
    bios_year = _year(bios.get("Date"))
    r.add(tl(f"Referencia: BIOS de {bios_year or '?'} (si se ha actualizado, el equipo puede ser más antiguo).",
             f"Reference: BIOS from {bios_year or '?'} (if updated, the computer may be older)."))
    found = 0

    # Placa base: número de serie
    serial = (bios.get("SerialNumber") or "").strip()
    if _GENERIC_SERIAL.match(serial):
        found += 1
        r.problem(tl("La BIOS no tiene número de serie del fabricante: la placa base probablemente se ha cambiado "
                     "(reparación) y no se volvió a programar.",
                     "The BIOS has no manufacturer serial number: the motherboard was probably replaced "
                     "(repair) and not reprogrammed."), WARN)
    enc_serial = (enc.get("SerialNumber") or "").strip()
    if serial and not _GENERIC_SERIAL.match(serial) and enc_serial and not _GENERIC_SERIAL.match(enc_serial) and serial != enc_serial \
            and re.search(r"lenovo|dell|hewlett|hp\b", maker, re.I):
        found += 1
        r.add(tl(f"El número de serie de la BIOS ({serial}) y el de la carcasa ({enc_serial}) no coinciden: posible placa cambiada.",
                 f"BIOS serial ({serial}) and chassis serial ({enc_serial}) differ: possibly replaced motherboard."))

    # Batería
    for b in w.get("bstatic", []):
        mk = (b.get("Maker") or "").strip()
        if _GENERIC_BATT.match(mk):
            found += 1
            r.problem(tl(f"Batería sin fabricante reconocible («{mk or 'vacío'}»): probablemente no es original.",
                         f"Battery without a recognisable maker (\"{mk or 'empty'}\"): probably not original."), WARN)
        else:
            r.add(tl(f"Batería: fabricante {mk}, modelo {b.get('DeviceName') or '?'}", f"Battery: maker {mk}, model {b.get('DeviceName') or '?'}"))
        by = _year(b.get("MDate"))
        if by and bios_year and by > bios_year + 1:
            found += 1
            r.add(tl(f"La batería es de {by}, más nueva que el equipo: se ha cambiado (no tiene por qué ser malo).",
                     f"The battery is from {by}, newer than the computer: it was replaced (not necessarily bad)."))

    # Pantalla integrada
    for m in w.get("monitors", []):
        if m.get("Tech") not in (11, 13, -2147483648, 2147483648):
            continue
        y = m.get("Year")
        r.add(tl(f"Pantalla integrada: {m.get('Maker')} {m.get('Name') or m.get('Product')} de {y or '?'}",
                 f"Built-in screen: {m.get('Maker')} {m.get('Name') or m.get('Product')} from {y or '?'}"))
        if y and bios_year and y > bios_year + 1:
            found += 1
            r.problem(tl(f"La pantalla es de {y}, más nueva que el equipo: probablemente se ha sustituido. "
                         "Pregunta al vendedor y revisa bien la imagen.",
                         f"The screen is from {y}, newer than the computer: probably replaced. Ask the seller and check the image."), WARN)

    # Discos
    for d in w.get("disks", []):
        if (d.get("Bus") or "").upper() == "USB":
            continue
        name = d.get("Name") or ""
        if _RETAIL_DISK.search(name):
            found += 1
            r.add(tl(f"Disco «{name}»: es un modelo de tienda, no de fábrica. Se ha cambiado o ampliado (suele ser una mejora).",
                     f"Disk \"{name}\": a retail model, not factory-fitted. It was replaced or upgraded (usually an improvement)."))
        hours = d.get("Hours")
        if hours is not None and bios_year and dt_year() - bios_year >= 2 and hours < 300:
            found += 1
            r.add(tl(f"Disco «{name}» con solo {hours} h de uso en un equipo de {bios_year} o anterior: disco cambiado (o equipo muy poco usado).",
                     f"Disk \"{name}\" has only {hours} h in a computer from {bios_year} or earlier: replaced (or barely used)."))

    # Memoria RAM
    mods = w.get("ram", [])
    kinds = {((m.get("Manufacturer") or "").strip(), (m.get("PartNumber") or "").strip()) for m in mods}
    if len(mods) > 1 and len(kinds) > 1:
        found += 1
        r.add(tl("Los módulos de RAM son de marcas o modelos distintos: se ha ampliado o cambiado la memoria.",
                 "The RAM modules are of different brands or models: memory was upgraded or replaced."))
    if not found:
        r.add(tl("No hay señales de piezas cambiadas.", "No signs of replaced parts."))
    r.add(tl("Cambiar piezas no es malo por sí mismo; sirve para preguntar al vendedor y revisar mejor esas piezas.",
             "Replaced parts aren't bad in themselves; this is to ask the seller and check those parts more closely."))
    return r.finish()


def dt_year():
    return time.localtime().tm_year


def test_gpu(ctx: Ctx) -> TestResult:
    r = TestResult("gpu", status=OK)
    w = ctx.data.get("win")
    gpus = (w or {}).get("gpu", []) if w else [{"Name": g} for g in (ctx.data.get("linux") or {}).get("gpu", [])]
    if not gpus:
        r.status = SKIP
        return r.finish()
    for g in gpus:
        name = g.get("Name") or "?"
        r.add(f"{name} · {tl('controlador', 'driver')} {g.get('DriverVersion') or '?'}")
        if "basic display" in name.lower() or "básico" in name.lower():
            r.problem(tl("La gráfica no tiene su controlador instalado (adaptador básico de Microsoft).",
                         "The graphics card has no driver (Microsoft Basic Display Adapter)."), WARN)
        code = g.get("ConfigManagerErrorCode")
        if code == 22:
            # Desactivada a propósito (p. ej. la gráfica integrada cuando hay una dedicada): no es un fallo
            others_ok = any(not o.get("ConfigManagerErrorCode") for o in gpus if o is not g)
            msg = tl(f"{name}: desactivada en el Administrador de dispositivos.", f"{name}: disabled in Device Manager.")
            if others_ok:
                r.add(msg + tl(" Es normal si usas otra tarjeta gráfica.", " This is normal if another graphics card is in use."))
            else:
                r.problem(msg + tl(" Actívala para tener imagen con aceleración.", " Enable it for accelerated graphics."), WARN)
        elif code:
            r.problem(tl(f"{name}: error de controlador (código {code}).",
                         f"{name}: driver error (code {code})."), FAIL)
    return r.finish()


def test_drivers(ctx: Ctx) -> TestResult:
    r = TestResult("drivers", status=OK)
    w = ctx.data.get("win")
    if not w:
        r.status = SKIP
        return r.finish()
    bad = [d for d in w.get("pnp", []) if d.get("ConfigManagerErrorCode")]
    if not bad:
        r.add(tl("Todos los dispositivos funcionan y tienen controlador.", "All devices work and have drivers."))
    for d in bad:
        code = d.get("ConfigManagerErrorCode")
        reason = {28: tl("sin controlador", "no driver"), 22: tl("desactivado", "disabled"),
                  10: tl("no puede iniciarse", "cannot start"), 43: tl("Windows lo ha detenido por un fallo", "stopped by Windows (fault)"),
                  45: tl("desconectado", "not connected")}.get(code, tl(f"código {code}", f"code {code}"))
        if code == 45:
            continue
        if code == 22:  # desactivado por el usuario: se informa, pero no baja la nota
            r.add(f"{d.get('Name') or d.get('Id')}: {reason}")
            continue
        r.problem(f"{d.get('Name') or d.get('Id')}: {reason}", FAIL if code == 43 else WARN)
    return r.finish()


def _netsh(*args) -> str:
    return run(["netsh", "wlan", *args], timeout=30)


def _wifi_signal(r: TestResult):
    """Intensidad de la señal y redes visibles (netsh, salida en español o inglés)."""
    out = _netsh("show", "interfaces")
    vals = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            vals[k.strip().lower()] = v.strip()

    def get(*keys):
        for k in keys:
            for kk, v in vals.items():
                if kk.startswith(k):
                    return v
        return ""

    signal = get("signal", "señal")
    if signal:
        ssid = get("ssid")
        radio = get("radio type", "tipo de radio")
        rate = get("receive rate", "velocidad de recepción")
        r.add(tl(f"Wi-Fi conectado a «{ssid}»: señal {signal} · {radio} · {rate} Mb/s",
                 f"Wi-Fi connected to \"{ssid}\": signal {signal} · {radio} · {rate} Mb/s"))
        try:
            r.metrics["wifi_signal"] = int(signal.strip("%"))
        except ValueError:
            pass
    nets = _netsh("show", "networks")
    if re.search(r"location|ubicaci", nets, re.I) and not re.search(r"^SSID \d+", nets, re.M):
        r.add(tl("Windows no deja listar redes wifi sin permiso de ubicación; se omite el recuento.",
                 "Windows won't list Wi-Fi networks without location permission; count skipped."))
        return
    count = len(re.findall(r"^SSID \d+ :", nets, re.M))
    r.add(tl(f"Redes wifi visibles: {count}", f"Visible Wi-Fi networks: {count}"))
    r.metrics["wifi_networks"] = count
    if count == 0 and not signal:
        r.problem(tl("La tarjeta wifi no ve ninguna red: antena desconectada, wifi apagado o modo avión.",
                     "The Wi-Fi card sees no networks: antenna disconnected, Wi-Fi off or airplane mode."), WARN)


def _bluetooth_scan(r: TestResult, seconds: int):
    try:
        import asyncio

        from bleak import BleakScanner

        devices = asyncio.run(BleakScanner.discover(timeout=seconds))
    except Exception as e:  # noqa: BLE001
        msg = str(e) or type(e).__name__
        r.add(tl(f"Búsqueda Bluetooth no disponible ({msg}). ¿Está el Bluetooth apagado?",
                 f"Bluetooth scan not available ({msg}). Is Bluetooth turned off?"))
        return
    names = sorted({d.name for d in devices if getattr(d, "name", None)})
    r.metrics["bt_devices"] = len(devices)
    r.add(tl(f"Bluetooth: {len(devices)} dispositivos encontrados cerca", f"Bluetooth: {len(devices)} devices found nearby")
          + (f" ({', '.join(names[:6])}{'…' if len(names) > 6 else ''})" if names else ""))
    if not devices:
        r.problem(tl("El Bluetooth no encuentra ningún dispositivo. Activa el Bluetooth del móvil y repite la prueba.",
                     "Bluetooth finds no devices. Turn on your phone's Bluetooth and repeat the test."), WARN)


# ---------------------------------------------------------------------------
# Temperaturas, ventiladores y voltajes
# ---------------------------------------------------------------------------

_RAILS = {"+12v": 12.0, "+5v": 5.0, "+3.3v": 3.3, "12v": 12.0, "5v": 5.0, "3.3v": 3.3, "3vcc": 3.3, "+3.3 v": 3.3}


def test_sensors(ctx: Ctx) -> TestResult:
    r = TestResult("sensors", status=OK)
    sens = sensors.get()
    if not sens.available and not IS_WINDOWS:
        # Linux (TestPC Live): sensores del núcleo mediante psutil
        try:
            temps = psutil.sensors_temperatures()
            fans = psutil.sensors_fans()
        except Exception:
            temps, fans = {}, {}
        for chip, lst in temps.items():
            vals = [x.current for x in lst if x.current]
            if vals:
                r.add(f"{chip}: {max(vals):.0f} °C")
        for chip, lst in fans.items():
            r.add(tl("Ventiladores ", "Fans ") + f"{chip}: " + ", ".join(f"{f.current:.0f} rpm" for f in lst))
        ct = sensors.cpu_temp([])
        if ct and ct >= 75:
            r.problem(tl(f"Procesador caliente en reposo ({ct:.0f} °C).", f"Processor hot at idle ({ct:.0f} °C)."), WARN)
        if not temps and not fans:
            r.status = INFO
            r.add(tl("Este equipo no informa de temperaturas.", "This computer doesn't report temperatures."))
        return r.finish()
    if not sens.available:
        r.status = INFO
        r.add(tl(f"Sensores avanzados no disponibles: {sens.error}", f"Advanced sensors not available: {sens.error}"))
        tc = sensors.cpu_temp([])
        if tc:
            r.add(tl(f"Temperatura del procesador: {tc:.0f} °C", f"Processor temperature: {tc:.0f} °C"))
        return r.finish()
    snap = sens.snapshot()
    temps = [s for s in snap if s["type"] == "Temperature" and 0 < s["value"] < 130]
    by_hw = {}
    for s in temps:
        by_hw.setdefault((s["hw_type"], s["hw"]), []).append(s)
    for (hwt, hw), lst in by_hw.items():
        top = max(lst, key=lambda x: x["value"])
        r.add(tl(f"{hw}: {top['value']:.0f} °C ({top['name']}, en reposo)", f"{hw}: {top['value']:.0f} °C ({top['name']}, idle)"))
    ct, gt = sensors.cpu_temp(snap), sensors.gpu_temp(snap)
    if ct:
        r.metrics["cpu_idle"] = round(ct)
        if ct >= 75:
            r.problem(tl(f"Procesador caliente en reposo ({ct:.0f} °C): polvo, ventilador o pasta térmica.",
                         f"Processor hot at idle ({ct:.0f} °C): dust, fan or thermal paste."), WARN)
    if gt:
        r.metrics["gpu_idle"] = round(gt)
        if gt >= 80:
            r.problem(tl(f"Tarjeta gráfica caliente en reposo ({gt:.0f} °C).", f"Graphics card hot at idle ({gt:.0f} °C)."), WARN)
    for s in temps:
        if s["hw_type"] == "Storage" and s["value"] >= 65:
            r.problem(tl(f"{s['hw']}: disco caliente ({s['value']:.0f} °C).", f"{s['hw']}: disk hot ({s['value']:.0f} °C)."), WARN)
    fl = sensors.fans(snap)
    if fl:
        r.add(tl("Ventiladores: ", "Fans: ") + "; ".join(f"{n}: {v:.0f} rpm" for n, v in fl))
    else:
        r.add(tl("No se leen las revoluciones de los ventiladores (muchos portátiles no las informan).",
                 "Fan speeds can't be read (many laptops don't report them)."))
    for s in snap:
        if s["type"] != "Voltage":
            continue
        nominal = _RAILS.get(s["name"].lower().replace(" ", ""))
        if not nominal:
            continue
        dev = (s["value"] - nominal) / nominal * 100
        r.add(f"{s['name']}: {s['value']:.2f} V ({dev:+.1f} %)")
        if abs(dev) > 7:
            r.problem(tl(f"Voltaje {s['name']} fuera de margen ({s['value']:.2f} V): posible fuente de alimentación defectuosa"
                         " (o el sensor de la placa no está bien calibrado).",
                         f"{s['name']} voltage out of range ({s['value']:.2f} V): possibly faulty power supply"
                         " (or a poorly calibrated board sensor)."), WARN)
    power = [s for s in snap if s["type"] == "Power" and "package" in s["name"].lower()]
    if power:
        r.add(tl(f"Consumo del procesador en reposo: {power[0]['value']:.0f} W", f"Processor idle power: {power[0]['value']:.0f} W"))
    return r.finish()


AUTO_TESTS = {
    "security": test_security,
    "parts": test_parts,
    "drivers": test_drivers,
    "disk_health": test_disk_health,
    "battery": test_battery,
    "sensors": test_sensors,
    "gpu": test_gpu,
    "readers": test_readers,
    "network": test_network,
    "disk_speed": test_disk_speed,
    "ram": test_ram,
    "cpu": test_cpu,
    "disk_surface": test_disk_surface,
}
