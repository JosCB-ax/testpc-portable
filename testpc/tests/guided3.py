"""Pruebas largas o especiales: autonomía real con uso simulado y suspensión/reanudación."""

import ctypes
import os
import re
import socket
import threading
import time

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QTextEdit, QVBoxLayout

from .. import sysinfo
from ..i18n import t, tl
from ..platform_utils import IS_WINDOWS, run
from .base import FAIL, INFO, OK, SKIP, WARN, TestResult
from .guided import ask
from .guided2 import PowerWorker, _get_brightness, _set_brightness

ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002


def _keep_awake(on: bool):
    if IS_WINDOWS:
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if on else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)


# ---------------------------------------------------------------------------
# Autonomía real
# ---------------------------------------------------------------------------

class LoadSimulator(threading.Thread):
    """Uso parecido a navegar y ofimática: ráfagas cortas de CPU y alguna lectura de disco."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop = False

    def run(self):
        last_io = 0
        path = psutil.Process().exe()
        while not self.stop:
            end = time.perf_counter() + 0.25
            x = 0
            while time.perf_counter() < end:
                x = (x * 31 + 7) % 1000003
            time.sleep(0.75)
            if time.time() - last_io > 30:
                last_io = time.time()
                try:
                    with open(path, "rb") as fh:
                        fh.read(8 * 1024 * 1024)
                except OSError:
                    pass


class AutonomyDialog(QDialog):
    def __init__(self, parent, full_mwh):
        super().__init__(parent)
        self.setWindowTitle(t("t_autonomy"))
        self.full_mwh = full_mwh
        self.target = None       # % que tiene que bajar
        self.phase = "choose"
        self.start_t = self.start_pct = None
        self.last = {}
        self.rates = []
        self.sim = None
        self.orig_brightness = None
        lay = QVBoxLayout(self)
        self.instr = QLabel(tl(
            "Esta prueba mide cuánto dura de verdad la batería. El programa simula un uso ligero (como navegar), "
            "pone el brillo al 50 % y no deja que la pantalla se apague. Elige la duración:",
            "This test measures how long the battery really lasts. The program simulates light use (like browsing), "
            "sets brightness to 50% and keeps the screen on. Choose the length:"))
        self.instr.setWordWrap(True)
        self.instr.setStyleSheet("font-size: 14px;")
        lay.addWidget(self.instr)
        row = QHBoxLayout()
        self.b_quick = QPushButton(tl("Estimación (baja un 5 %, ~15-30 min)", "Estimate (drops 5%, ~15-30 min)"))
        self.b_quick.clicked.connect(lambda: self._choose(5))
        self.b_long = QPushButton(tl("Completa (baja hasta el 10 %, varias horas)", "Full (down to 10%, several hours)"))
        self.b_long.clicked.connect(lambda: self._choose(None))
        row.addWidget(self.b_quick)
        row.addWidget(self.b_long)
        lay.addLayout(row)
        self.live = QLabel()
        self.live.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.live)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        lay.addWidget(self.bar)
        row = QHBoxLayout()
        row.addStretch()
        self.stop_btn = QPushButton(tl("Parar y calcular", "Stop and calculate"))
        self.stop_btn.clicked.connect(self.accept)
        row.addWidget(self.stop_btn)
        lay.addLayout(row)
        self.worker = PowerWorker()
        self.worker.sample.connect(self._sample)
        self.resize(640, 260)

    def _choose(self, drop):
        b = psutil.sensors_battery()
        self.target = drop if drop else max(5, (b.percent if b else 100) - 10)
        self.b_quick.setEnabled(False)
        self.b_long.setEnabled(False)
        self.phase = "unplug"
        self.instr.setText(tl("Desenchufa el cargador para empezar. Puedes dejar el portátil solo; no lo uses durante la prueba.",
                              "Unplug the charger to start. You can leave the laptop alone; don't use it during the test."))
        self.orig_brightness = _get_brightness() if IS_WINDOWS else None
        if self.orig_brightness is not None:
            _set_brightness(50)
        _keep_awake(True)
        self.worker.start()

    def _sample(self, d):
        self.last = d
        now = time.time()
        pct = d.get("percent")
        if self.phase == "unplug" and d.get("plugged") is False and pct is not None:
            self.phase = "run"
            self.start_t, self.start_pct = now, pct
            self.sim = LoadSimulator()
            self.sim.start()
            self.instr.setText(tl("Midiendo... Si vuelves a enchufar el cargador, la prueba se para y calcula con lo medido.",
                                  "Measuring... If you plug the charger back in, the test stops and uses what was measured."))
        elif self.phase == "run":
            if d.get("discharge"):
                self.rates.append(d["discharge"])
            drop = self.start_pct - (pct or self.start_pct)
            el = now - self.start_t
            self.bar.setValue(int(min(drop / self.target, 1) * 1000))
            est = self.estimate()
            txt = tl(f"{pct:.0f} % · ha bajado {drop:.0f} % en {el / 60:.0f} min", f"{pct:.0f}% · dropped {drop:.0f}% in {el / 60:.0f} min")
            if est:
                txt += tl(f" · autonomía estimada: {est:.1f} h", f" · estimated runtime: {est:.1f} h")
            self.live.setText(txt)
            if d.get("plugged") or drop >= self.target:
                self.accept()

    def estimate(self):
        """Horas de 100 % a 0 % con este uso."""
        if self.phase != "run" or not self.start_t:
            return None
        el_h = (time.time() - self.start_t) / 3600
        drop = self.start_pct - (self.last.get("percent") or self.start_pct)
        if drop >= 2 and el_h > 0:
            return 100 / (drop / el_h)
        if len(self.rates) >= 10 and self.full_mwh:
            return self.full_mwh / (sum(self.rates) / len(self.rates))
        return None

    def done(self, code):
        self.worker.stop = True
        self.worker.wait(3000)
        if self.sim:
            self.sim.stop = True
        _keep_awake(False)
        if self.orig_brightness is not None:
            _set_brightness(self.orig_brightness)
        super().done(code)


def test_autonomy(parent) -> TestResult:
    r = TestResult("autonomy")
    b = sysinfo.battery_info(parent.data) if getattr(parent, "data", None) else None
    if not b or psutil.sensors_battery() is None:
        r.status = SKIP
        r.add(tl("Sin batería: prueba solo para portátiles.", "No battery: laptops only."))
        return r.finish()
    dlg = AutonomyDialog(parent, b.get("full") or 0)
    dlg.exec()
    est = dlg.estimate()
    if dlg.phase != "run" or not est:
        r.status = SKIP
        r.add(tl("No dio tiempo a medir (hace falta que baje al menos un 2 %).", "Not enough time to measure (needs at least a 2% drop)."))
        return r.finish()
    r.status = OK
    el = (time.time() - dlg.start_t) / 60
    drop = dlg.start_pct - (dlg.last.get("percent") or dlg.start_pct)
    r.metrics["autonomy_h"] = round(est, 1)
    r.add(tl(f"Autonomía real estimada con uso ligero y brillo al 50 %: {est:.1f} horas",
             f"Estimated real runtime with light use and 50% brightness: {est:.1f} hours"))
    r.add(tl(f"Medido: bajó {drop:.0f} % en {el:.0f} minutos", f"Measured: dropped {drop:.0f}% in {el:.0f} minutes"))
    if dlg.rates:
        r.add(tl(f"Consumo medio: {sum(dlg.rates) / len(dlg.rates) / 1000:.1f} W", f"Average draw: {sum(dlg.rates) / len(dlg.rates) / 1000:.1f} W"))
    if drop < 5:
        r.add(tl("Con menos de un 5 % de bajada la estimación es aproximada.", "With less than a 5% drop the estimate is approximate."))
    if est < 1.5:
        r.problem(tl("La batería dura muy poco: conviene cambiarla.", "The battery lasts very little: replace it."), FAIL)
        r.score = 20
    elif est < 3:
        r.problem(tl("Autonomía baja para un portátil.", "Low runtime for a laptop."), WARN)
        r.score = 60
    else:
        r.score = min(100, 60 + est * 8)
    return r.finish()


# ---------------------------------------------------------------------------
# Suspensión y reanudación
# ---------------------------------------------------------------------------

def _sleep_states() -> str:
    if not IS_WINDOWS:
        return ""
    out = run(["powercfg", "/a"], timeout=20)
    # Primera sección: estados disponibles (antes de "no están disponibles" / "not available")
    m = re.split(r"\n\s*\n.*(no están disponibles|not available).*", out, maxsplit=1, flags=re.I)
    return (m[0] if m else out).strip()


def _wake_timer(seconds: int):
    """Programa un temporizador que despierta el equipo (si Windows permite los temporizadores de reactivación)."""
    if not IS_WINDOWS:
        return None
    k32 = ctypes.windll.kernel32
    h = k32.CreateWaitableTimerW(None, True, None)
    due = ctypes.c_longlong(-seconds * 10_000_000)
    k32.SetWaitableTimer(h, ctypes.byref(due), 0, None, None, True)
    return h


def _internet() -> bool:
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=4).close()
        return True
    except OSError:
        return False


class SleepDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_sleep"))
        self.gap = 0.0
        self.resumed_at = None
        self.net_before = _internet()
        self.net_after = None
        self.timer_handle = None
        lay = QVBoxLayout(self)
        states = _sleep_states()
        lab = QLabel(tl("Estados de suspensión disponibles:", "Available sleep states:"))
        lay.addWidget(lab)
        box = QTextEdit()
        box.setReadOnly(True)
        box.setPlainText(states or tl("(no disponible)", "(not available)"))
        box.setMaximumHeight(110)
        lay.addWidget(box)
        self.instr = QLabel(tl(
            "Pulsa «Suspender ahora» o suspende el equipo tú mismo (cierra la tapa o pulsa el botón de encendido). "
            "Espera unos 20 segundos y despiértalo pulsando una tecla, abriendo la tapa o con el botón de encendido.",
            "Press \"Sleep now\" or put the computer to sleep yourself (close the lid or press the power button). "
            "Wait about 20 seconds and wake it with a key, by opening the lid or with the power button."))
        self.instr.setWordWrap(True)
        self.instr.setStyleSheet("font-size: 14px;")
        lay.addWidget(self.instr)
        self.state = QLabel(tl("Esperando la suspensión...", "Waiting for sleep..."))
        self.state.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.state)
        row = QHBoxLayout()
        go = QPushButton(tl("Suspender ahora", "Sleep now"))
        go.clicked.connect(self._sleep_now)
        go.setEnabled(IS_WINDOWS)
        row.addWidget(go)
        row.addStretch()
        fin = QPushButton(t("finish"))
        fin.clicked.connect(self.accept)
        row.addWidget(fin)
        lay.addLayout(row)
        self.last_tick = time.time()
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._tick)
        self.tick.start(1000)
        self.resize(620, 360)

    def _sleep_now(self):
        self.state.setText(tl("Suspendiendo en 3 segundos... (intentará despertarse solo a los 30 s)",
                              "Sleeping in 3 seconds... (it will try to wake itself after 30 s)"))
        QTimer.singleShot(3000, self._do_sleep)

    def _do_sleep(self):
        self.timer_handle = _wake_timer(30)
        try:
            ctypes.windll.powrprof.SetSuspendState(False, False, False)
        except Exception as e:  # noqa: BLE001
            self.state.setText(str(e))

    def _tick(self):
        now = time.time()
        gap = now - self.last_tick
        self.last_tick = now
        if gap > 8 and not self.resumed_at:
            self.gap = gap
            self.resumed_at = now
            self.state.setText(tl(f"Ha vuelto de la suspensión ({gap:.0f} s dormido). Comprobando...",
                                  f"Resumed from sleep ({gap:.0f} s asleep). Checking..."))
        if self.resumed_at and self.net_after is None and now - self.resumed_at > 12:
            self.net_after = _internet()
            self.accept()

    def done(self, code):
        self.tick.stop()
        if self.timer_handle:
            ctypes.windll.kernel32.CloseHandle(self.timer_handle)
        super().done(code)


def test_sleep(parent) -> TestResult:
    r = TestResult("sleep")
    dlg = SleepDialog(parent)
    dlg.exec()
    if not dlg.resumed_at:
        r.status = SKIP
        r.add(tl("No se ha detectado ninguna suspensión.", "No sleep was detected."))
        if ask(parent, tl("¿Intentaste suspender el equipo y no se durmió (o no volvió)?",
                          "Did you try to put the computer to sleep and it didn't sleep (or didn't come back)?"), t("t_sleep")):
            r.problem(tl("El equipo no entra en suspensión correctamente.", "The computer doesn't go to sleep properly."), FAIL)
        return r.finish()
    r.status = OK
    r.add(tl(f"Suspensión y reanudación detectadas ({dlg.gap:.0f} s dormido).", f"Sleep and resume detected ({dlg.gap:.0f} s asleep)."))
    if dlg.net_before:
        if dlg.net_after:
            r.add(tl("La conexión a Internet volvió sola tras despertar.", "Internet came back by itself after waking."))
        else:
            r.problem(tl("Tras despertar no volvió la conexión de red en 12 s (fallo típico de wifi al reanudar).",
                         "After waking, the network didn't come back within 12 s (typical Wi-Fi resume issue)."), WARN)
    ok = ask(parent, tl("Después de despertar, ¿funcionan bien la pantalla, el teclado, el touchpad/ratón y el sonido?",
                        "After waking, do the screen, keyboard, touchpad/mouse and sound work properly?"), t("t_sleep"))
    if ok is False:
        r.problem(tl("Algo no funciona bien al volver de la suspensión.", "Something doesn't work properly after resuming."), FAIL)
    return r.finish()


GUIDED3_TESTS = {"sleep": test_sleep, "autonomy": test_autonomy}
