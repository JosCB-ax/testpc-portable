"""Más pruebas guiadas: táctil y lápiz, salidas de vídeo, auriculares, brillo y cargador/batería."""

import os
import tempfile
import time

import psutil
from PySide6.QtCore import QPointF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QInputDevice, QPainter, QPen, QPixmap, QPointingDevice
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from .. import sysinfo
from ..i18n import t, tl
from ..platform_utils import IS_WINDOWS, ps_json, ps_value
from .base import FAIL, INFO, OK, SKIP, WARN, TestResult
from .guided import SoundStep, _make_sounds, ask, info


def _buttons(parent_layout, dlg, finish=True, extra=()):
    row = QHBoxLayout()
    for label, slot in extra:
        b = QPushButton(label)
        b.clicked.connect(slot)
        row.addWidget(b)
    row.addStretch()
    if finish:
        b = QPushButton(t("finish"))
        b.clicked.connect(dlg.accept)
        row.addWidget(b)
    parent_layout.addLayout(row)


# ---------------------------------------------------------------------------
# Pantalla táctil y lápiz
# ---------------------------------------------------------------------------

def _input_devices():
    touch = pen = False
    for d in QInputDevice.devices():
        if d.type() == QInputDevice.DeviceType.TouchScreen:
            touch = True
        if d.type() in (QInputDevice.DeviceType.Stylus, QInputDevice.DeviceType.Airbrush):
            pen = True
    return touch, pen


class DrawCanvas(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_AcceptTouchEvents)
        self.setAttribute(Qt.WA_StaticContents)
        self.pix = None
        self.max_points = 0
        self.touched = False
        self.pen_used = False
        self.pressures = []
        self.eraser = False
        self.last = {}
        self.setMinimumSize(700, 400)
        # Cuadrícula de dianas para comprobar todas las zonas de la pantalla
        self.targets = [(x, y) for y in (0.1, 0.5, 0.9) for x in (0.05, 0.35, 0.65, 0.95)]
        self.hit_targets = set()

    def resizeEvent(self, e):
        new = QPixmap(self.size())
        new.fill(Qt.white)
        if self.pix:
            QPainter(new).drawPixmap(0, 0, self.pix)
        self.pix = new

    def _line(self, a: QPointF, b: QPointF, width, color):
        p = QPainter(self.pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a, b)
        p.end()
        for i, (tx, ty) in enumerate(self.targets):
            if abs(b.x() - tx * self.width()) < 40 and abs(b.y() - ty * self.height()) < 40:
                self.hit_targets.add(i)
        self.update()

    def event(self, e):
        if e.type() in (e.Type.TouchBegin, e.Type.TouchUpdate, e.Type.TouchEnd):
            self.touched = True
            pts = e.points()
            self.max_points = max(self.max_points, len(pts))
            colors = [QColor("#e53935"), QColor("#1e88e5"), QColor("#43a047"), QColor("#fb8c00"), QColor("#8e24aa")]
            for pt in pts:
                pid = pt.id()
                pos = pt.position()
                prev = self.last.get(pid, pos)
                self._line(prev, pos, 6, colors[pid % len(colors)])
                self.last[pid] = pos
            if e.type() == e.Type.TouchEnd:
                self.last.clear()
            self.changed.emit()
            e.accept()
            return True
        return super().event(e)

    def tabletEvent(self, e):
        self.pen_used = True
        pos = e.position()
        if e.type() == e.Type.TabletPress:
            self.last["pen"] = pos
        pr = e.pressure()
        self.pressures.append(pr)
        if e.pointerType() == QPointingDevice.PointerType.Eraser:
            self.eraser = True
        prev = self.last.get("pen", pos)
        self._line(prev, pos, 1 + pr * 10, QColor("#212121"))
        self.last["pen"] = pos
        self.changed.emit()
        e.accept()

    def mousePressEvent(self, e):
        self.last["mouse"] = e.position()

    def mouseMoveEvent(self, e):
        prev = self.last.get("mouse", e.position())
        self._line(prev, e.position(), 3, QColor("#9e9e9e"))
        self.last["mouse"] = e.position()

    def paintEvent(self, _):
        p = QPainter(self)
        if self.pix:
            p.drawPixmap(0, 0, self.pix)
        for i, (tx, ty) in enumerate(self.targets):
            c = QColor("#43a047") if i in self.hit_targets else QColor("#bdbdbd")
            p.setPen(QPen(c, 3))
            p.drawEllipse(QPointF(tx * self.width(), ty * self.height()), 22, 22)


class TouchDialog(QDialog):
    def __init__(self, parent, has_touch, has_pen):
        super().__init__(parent)
        self.setWindowTitle(t("t_touch"))
        lay = QVBoxLayout(self)
        txt = []
        if has_touch:
            txt.append(tl("Toca y arrastra el dedo por toda la pantalla pasando por todos los círculos. Prueba también con 2 o más dedos a la vez.",
                          "Touch and drag your finger across the whole screen through every circle. Also try 2 or more fingers at once."))
        if has_pen:
            txt.append(tl("Dibuja con el lápiz apretando más y menos: la línea debe hacerse más gruesa al apretar.",
                          "Draw with the pen pressing harder and softer: the line should get thicker when pressing."))
        lab = QLabel("\n".join(txt))
        lab.setWordWrap(True)
        lay.addWidget(lab)
        self.canvas = DrawCanvas()
        self.canvas.changed.connect(self._update)
        lay.addWidget(self.canvas, 1)
        self.stats = QLabel()
        lay.addWidget(self.stats)
        _buttons(lay, self)
        self._update()

    def _update(self):
        c = self.canvas
        pr = f"{min(c.pressures):.2f}–{max(c.pressures):.2f}" if c.pressures else "-"
        self.stats.setText(tl(f"Zonas tocadas: {len(c.hit_targets)}/{len(c.targets)} · dedos a la vez: {c.max_points} · presión del lápiz: {pr}",
                              f"Areas touched: {len(c.hit_targets)}/{len(c.targets)} · simultaneous fingers: {c.max_points} · pen pressure: {pr}"))


def test_touch(parent) -> TestResult:
    r = TestResult("touch")
    has_touch, has_pen = _input_devices()
    if not has_touch and not has_pen:
        r.status = INFO
        r.add(tl("El equipo no tiene pantalla táctil ni lápiz.", "The computer has no touchscreen or pen."))
        return r.finish()
    dlg = TouchDialog(parent, has_touch, has_pen)
    dlg.showMaximized()
    dlg.exec()
    c = dlg.canvas
    if not c.touched and not c.pen_used:
        if ask(parent, tl("No se ha detectado ningún toque. ¿Has intentado tocar la pantalla?",
                          "No touch was detected. Did you try touching the screen?"), t("t_touch")):
            r.problem(tl("La pantalla táctil no responde.", "The touchscreen doesn't respond."), FAIL)
        else:
            r.status = SKIP
        return r.finish()
    r.status = OK
    if has_touch:
        r.add(tl(f"Táctil: {len(c.hit_targets)}/{len(c.targets)} zonas, hasta {c.max_points} dedos a la vez",
                 f"Touch: {len(c.hit_targets)}/{len(c.targets)} areas, up to {c.max_points} fingers at once"))
        if c.touched and len(c.hit_targets) < len(c.targets):
            if ask(parent, tl("Algunos círculos no se han marcado. ¿Hay zonas de la pantalla que no responden al tocar?",
                              "Some circles weren't marked. Are there areas of the screen that don't respond to touch?"), t("t_touch")):
                r.problem(tl("Zonas de la pantalla táctil que no responden.", "Areas of the touchscreen don't respond."), FAIL)
        if c.touched and c.max_points < 2:
            r.add(tl("No se ha probado la multitáctil (2 dedos).", "Multi-touch (2 fingers) was not tested."))
    if has_pen:
        if c.pen_used:
            pr = (min(c.pressures), max(c.pressures)) if c.pressures else (0, 0)
            r.add(tl(f"Lápiz: presión {pr[0]:.2f}–{pr[1]:.2f}" + (" · goma detectada" if c.eraser else ""),
                     f"Pen: pressure {pr[0]:.2f}–{pr[1]:.2f}" + (" · eraser detected" if c.eraser else "")))
            if pr[1] - pr[0] < 0.2:
                r.problem(tl("El lápiz no detecta bien la presión.", "The pen doesn't detect pressure properly."), WARN)
        else:
            r.add(tl("Hay lápiz compatible, pero no se ha usado.", "A pen is supported but wasn't used."))
    return r.finish()


# ---------------------------------------------------------------------------
# Salidas de vídeo
# ---------------------------------------------------------------------------

class VideoOutDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_video_out"))
        self.port = 1
        self.results = []
        lay = QVBoxLayout(self)
        lab = QLabel(tl("Conecta un monitor o televisor en cada salida de vídeo (HDMI, DisplayPort, USB-C, VGA...), una cada vez. "
                        "El programa detectará la pantalla nueva. Después desconéctala y pasa a la siguiente.",
                        "Connect a monitor or TV to each video output (HDMI, DisplayPort, USB-C, VGA...), one at a time. "
                        "The program will detect the new screen. Then disconnect it and move to the next one."))
        lab.setWordWrap(True)
        lay.addWidget(lab)
        self.current = QLabel()
        lay.addWidget(self.current)
        row = QHBoxLayout()
        row.addWidget(QLabel(tl("Nombre de la salida (p. ej. «HDMI lateral»):", "Output name (e.g. \"side HDMI\"):")))
        self.label_edit = QLineEdit()
        row.addWidget(self.label_edit, 1)
        lay.addLayout(row)
        self.state = QLabel()
        self.state.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.state)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        _buttons(lay, self, extra=[(tl("Esta salida no funciona", "This output doesn't work"), self._bad)])
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._added)
        app.screenRemoved.connect(self._removed)
        self._refresh()
        self.resize(640, 420)

    def _name(self):
        return self.label_edit.text().strip() or tl(f"Salida {self.port}", f"Output {self.port}")

    def _refresh(self):
        screens = QGuiApplication.screens()
        self.current.setText(tl("Pantallas conectadas ahora: ", "Screens connected now: ")
                             + ", ".join(f"{s.name()} ({s.size().width()}x{s.size().height()} {s.refreshRate():.0f} Hz)" for s in screens))
        self.state.setText(tl(f"Esperando una pantalla en la salida {self.port}...", f"Waiting for a screen on output {self.port}..."))

    def _added(self, screen):
        g = screen.geometry()
        line = f"{self._name()}: {screen.manufacturer()} {screen.model()} {screen.name()} · {g.width()}x{g.height()} @ {screen.refreshRate():.0f} Hz"
        self.results.append({"label": self._name(), "ok": True, "detail": line})
        self.list.addItem("✔ " + line)
        self.port += 1
        self.label_edit.clear()
        self._refresh()
        self.state.setText(tl("Detectada. Comprueba que se ve imagen en esa pantalla, desconéctala y prueba la siguiente salida.",
                              "Detected. Check there is a picture on that screen, disconnect it and try the next output."))

    def _removed(self, _screen):
        QTimer.singleShot(300, self._refresh)

    def _bad(self):
        self.results.append({"label": self._name(), "ok": False, "detail": ""})
        self.list.addItem(f"✘ {self._name()}: " + tl("no funciona", "doesn't work"))
        self.port += 1
        self.label_edit.clear()
        self._refresh()

    def done(self, code):
        app = QGuiApplication.instance()
        try:
            app.screenAdded.disconnect(self._added)
            app.screenRemoved.disconnect(self._removed)
        except (RuntimeError, TypeError):
            pass
        super().done(code)


def test_video_out(parent) -> TestResult:
    r = TestResult("video_out")
    dlg = VideoOutDialog(parent)
    dlg.exec()
    if not dlg.results:
        r.status = SKIP
        r.add(tl("No se ha probado ninguna salida de vídeo.", "No video output was tested."))
        return r.finish()
    r.status = OK
    for res in dlg.results:
        if res["ok"]:
            r.add(res["detail"])
        else:
            r.problem(tl(f"{res['label']}: no da imagen.", f"{res['label']}: no picture."), FAIL)
    return r.finish()


# ---------------------------------------------------------------------------
# Toma de auriculares
# ---------------------------------------------------------------------------

class HeadphoneWait(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_headphones"))
        self.result = None  # "detected", "nodetect", "none"
        self.before = {d.id().data(): d.description() for d in QMediaDevices.audioOutputs()}
        self.default = QMediaDevices.defaultAudioOutput().id().data()
        lay = QVBoxLayout(self)
        lab = QLabel(tl("Conecta unos auriculares en la toma de auriculares (minijack 3,5 mm) del equipo.",
                        "Plug headphones into the computer's headphone jack (3.5 mm)."))
        lab.setWordWrap(True)
        lay.addWidget(lab)
        self.state = QLabel(tl("Esperando...", "Waiting..."))
        self.state.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.state)
        _buttons(lay, self, finish=False, extra=[
            (tl("Ya están conectados", "They're plugged in"), lambda: self._end("nodetect")),
            (tl("No tiene toma de auriculares", "No headphone jack"), lambda: self._end("none"))])
        self.devices = QMediaDevices(self)
        self.devices.audioOutputsChanged.connect(self._check)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check)
        self.timer.start(1000)
        self.found = ""
        self.resize(520, 180)

    def _check(self):
        now = {d.id().data(): d.description() for d in QMediaDevices.audioOutputs()}
        new = [v for k, v in now.items() if k not in self.before]
        default = QMediaDevices.defaultAudioOutput()
        if new or default.id().data() != self.default:
            self.found = new[0] if new else default.description()
            self._end("detected")

    def _end(self, res):
        self.result = res
        self.timer.stop()
        self.accept()


def test_headphones(parent) -> TestResult:
    r = TestResult("headphones")
    dlg = HeadphoneWait(parent)
    dlg.exec()
    if dlg.result in (None, "none"):
        r.status = INFO if dlg.result == "none" else SKIP
        r.add(tl("Sin toma de auriculares o prueba saltada.", "No headphone jack or test skipped."))
        return r.finish()
    if dlg.result == "detected":
        r.add(tl(f"Auriculares detectados por Windows: {dlg.found}", f"Headphones detected: {dlg.found}"))
    else:
        r.add(tl("Windows no ha avisado al conectarlos (es normal en algunos equipos).",
                 "Windows didn't report the connection (normal on some computers)."))
    folder = tempfile.mkdtemp(prefix="testpc_")
    files = _make_sounds(folder)
    answers = {}
    for key, q in (("left", tl("¿Oyes el pitido SOLO por el lado IZQUIERDO de los auriculares?",
                               "Do you hear the beep ONLY in the LEFT side of the headphones?")),
                   ("right", tl("¿Oyes el pitido SOLO por el lado DERECHO de los auriculares?",
                                "Do you hear the beep ONLY in the RIGHT side of the headphones?"))):
        step = SoundStep(parent, files[key], q)
        step.setWindowTitle(t("t_headphones"))
        step.exec()
        answers[key] = step.answer
    for f in files.values():
        try:
            os.remove(f)
        except OSError:
            pass
    if all(v is None for v in answers.values()):
        r.status = SKIP
        return r.finish()
    r.status = OK
    for side, label in (("left", tl("izquierdo", "left")), ("right", tl("derecho", "right"))):
        if answers[side] is False:
            r.problem(tl(f"No se oye bien el canal {label} por la toma de auriculares.",
                         f"The {label} channel isn't heard properly through the headphone jack."), FAIL)
    return r.finish()


# ---------------------------------------------------------------------------
# Brillo y teclas de brillo
# ---------------------------------------------------------------------------

def _get_brightness():
    rows = ps_json("Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness | Select CurrentBrightness", 15)
    return rows[0].get("CurrentBrightness") if rows else None


def _set_brightness(level: int):
    ps_value("Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | "
             f"Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=0; Brightness={int(level)}}} | Out-Null", 15)


class BrightnessKeys(QDialog):
    def __init__(self, parent, start):
        super().__init__(parent)
        self.setWindowTitle(t("t_brightness"))
        self.start = start
        self.seen = {start}
        lay = QVBoxLayout(self)
        lab = QLabel(tl("Pulsa las teclas de subir y bajar el brillo del teclado (a veces junto con la tecla Fn).",
                        "Press the keyboard's brightness up and down keys (sometimes together with Fn)."))
        lab.setWordWrap(True)
        lay.addWidget(lab)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(start)
        lay.addWidget(self.bar)
        _buttons(lay, self)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(700)
        self.resize(480, 160)

    def _poll(self):
        v = _get_brightness()
        if v is not None:
            self.seen.add(v)
            self.bar.setValue(v)


def test_brightness(parent) -> TestResult:
    r = TestResult("brightness")
    if not IS_WINDOWS:
        r.status = SKIP
        return r.finish()
    original = _get_brightness()
    if original is None:
        r.status = INFO
        r.add(tl("El brillo se ajusta en el propio monitor (pantalla externa o de sobremesa).",
                 "Brightness is adjusted on the monitor itself (external or desktop screen)."))
        return r.finish()
    r.status = OK
    r.add(tl(f"Brillo actual: {original} %", f"Current brightness: {original} %"))
    try:
        _set_brightness(10)
        time.sleep(1.2)
        dark = ask(parent, tl("He bajado el brillo al 10 %. ¿Se ha oscurecido la pantalla?",
                              "I lowered brightness to 10%. Did the screen get darker?"), t("t_brightness"))
        _set_brightness(100)
        time.sleep(1.2)
        bright = ask(parent, tl("Ahora está al 100 %. ¿Se ve la pantalla con brillo máximo, sin parpadeos?",
                                "Now it's at 100%. Is the screen at full brightness, without flicker?"), t("t_brightness"))
        if dark is False or bright is False:
            r.problem(tl("La pantalla no cambia de brillo correctamente (retroiluminación o controlador).",
                         "The screen doesn't change brightness properly (backlight or driver)."), FAIL)
        dlg = BrightnessKeys(parent, _get_brightness() or 100)
        dlg.exec()
        if len(dlg.seen) > 1:
            r.add(tl("Teclas de brillo: funcionan.", "Brightness keys: working."))
        elif ask(parent, tl("No se ha detectado cambio con las teclas. ¿El teclado tiene teclas de brillo?",
                            "No change was detected with the keys. Does the keyboard have brightness keys?"), t("t_brightness")):
            r.problem(tl("Las teclas de brillo no funcionan (puede faltar el software del fabricante).",
                         "Brightness keys don't work (manufacturer software may be missing)."), WARN)
    finally:
        _set_brightness(original)
    return r.finish()


# ---------------------------------------------------------------------------
# Cargador y consumo real de la batería
# ---------------------------------------------------------------------------

def _battery_status():
    """Datos en vivo de la batería: mW de descarga/carga, mWh restantes, enchufado, cargando."""
    rows = ps_json("Get-CimInstance -Namespace root\\wmi BatteryStatus | Select DischargeRate,ChargeRate,RemainingCapacity,"
                   "PowerOnline,Charging,Discharging", 15) if IS_WINDOWS else []
    b = psutil.sensors_battery()
    d = {"percent": b.percent if b else None, "plugged": b.power_plugged if b else None,
         "discharge": None, "charge": None, "remaining": None, "charging": None}
    if rows:
        d["discharge"] = sum(int(x.get("DischargeRate") or 0) for x in rows) or None
        d["charge"] = sum(int(x.get("ChargeRate") or 0) for x in rows) or None
        d["remaining"] = sum(int(x.get("RemainingCapacity") or 0) for x in rows) or None
        d["charging"] = any(x.get("Charging") for x in rows)
        if d["plugged"] is None:
            d["plugged"] = any(x.get("PowerOnline") for x in rows)
    return d


class PowerWorker(QThread):
    sample = Signal(dict)

    def __init__(self):
        super().__init__()
        self.stop = False

    def run(self):
        while not self.stop:
            d = _battery_status()
            d["cpu"] = psutil.cpu_percent(interval=None)
            self.sample.emit(d)
            for _ in range(20):
                if self.stop:
                    break
                time.sleep(0.1)


class PowerDialog(QDialog):
    def __init__(self, parent, seconds, full_capacity):
        super().__init__(parent)
        self.setWindowTitle(t("t_power"))
        self.seconds = seconds
        self.full_capacity = full_capacity
        self.phase = "unplug"
        self.samples = []
        self.unplug_t = None
        self.plug_t = None
        self.after_plug = []
        self.skipped = False
        lay = QVBoxLayout(self)
        self.instr = QLabel()
        self.instr.setWordWrap(True)
        self.instr.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.instr)
        self.live = QLabel()
        lay.addWidget(self.live)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        lay.addWidget(self.bar)
        _buttons(lay, self, finish=False, extra=[(t("skip"), self._skip)])
        self.worker = PowerWorker()
        self.worker.sample.connect(self._sample)
        self.worker.start()
        self._set_instr()
        self.resize(560, 200)

    def _skip(self):
        self.skipped = True
        self.accept()

    def _set_instr(self):
        if self.phase == "unplug":
            self.instr.setText(tl("1. Desenchufa el cargador del portátil.", "1. Unplug the laptop's charger."))
        elif self.phase == "measure":
            self.instr.setText(tl(f"2. Midiendo el consumo con batería durante {self.seconds} s. Usa el equipo con normalidad.",
                                  f"2. Measuring battery power draw for {self.seconds} s. Use the computer normally."))
        elif self.phase == "plug":
            self.instr.setText(tl("3. Vuelve a enchufar el cargador.", "3. Plug the charger back in."))
        else:
            self.instr.setText(tl("4. Comprobando que carga...", "4. Checking that it charges..."))

    def _sample(self, d):
        now = time.time()
        pct = d.get("percent")
        txt = tl("Enchufado" if d.get("plugged") else "Con batería", "Plugged in" if d.get("plugged") else "On battery")
        if pct is not None:
            txt += f" · {pct:.0f} %"
        if d.get("discharge"):
            txt += tl(f" · gastando {d['discharge'] / 1000:.1f} W", f" · draining {d['discharge'] / 1000:.1f} W")
        if d.get("charge"):
            txt += tl(f" · cargando a {d['charge'] / 1000:.1f} W", f" · charging at {d['charge'] / 1000:.1f} W")
        self.live.setText(txt)
        if self.phase == "unplug" and d.get("plugged") is False:
            self.phase, self.unplug_t = "measure", now
            self._set_instr()
        elif self.phase == "measure":
            self.samples.append(d)
            el = now - self.unplug_t
            self.bar.setValue(int(min(el / self.seconds, 1) * 1000))
            if d.get("plugged"):
                self.phase = "check"
                self.plug_t = now
                self._set_instr()
            elif el >= self.seconds:
                self.phase = "plug"
                self._set_instr()
        elif self.phase == "plug" and d.get("plugged"):
            self.phase, self.plug_t = "check", now
            self._set_instr()
        elif self.phase == "check":
            self.after_plug.append(d)
            if now - self.plug_t >= 12:
                self.accept()

    def done(self, code):
        self.worker.stop = True
        self.worker.wait(3000)
        super().done(code)


def test_power(parent) -> TestResult:
    r = TestResult("power")
    b = sysinfo.battery_info(parent.data) if getattr(parent, "data", None) else None
    if not b or psutil.sensors_battery() is None:
        r.status = SKIP
        r.add(tl("Sin batería: prueba solo para portátiles.", "No battery: laptops only."))
        return r.finish()
    seconds = 300 if getattr(parent, "mode", "quick") == "full" else 60
    dlg = PowerDialog(parent, seconds, b.get("full") or 0)
    dlg.exec()
    if dlg.skipped or not dlg.samples:
        r.status = SKIP
        return r.finish()
    r.status = OK
    rates = [s["discharge"] for s in dlg.samples if s.get("discharge")]
    cpu = sum(s.get("cpu") or 0 for s in dlg.samples) / len(dlg.samples)
    if rates:
        watts = sum(rates) / len(rates) / 1000
        r.metrics["drain_w"] = round(watts, 1)
        r.add(tl(f"Consumo con batería: {watts:.1f} W (uso medio del procesador {cpu:.0f} %)",
                 f"Battery power draw: {watts:.1f} W (average CPU use {cpu:.0f} %)"))
        full = b.get("full") or 0
        if full and watts > 0:
            hours = full / 1000 / watts
            r.metrics["autonomy_h"] = round(hours, 1)
            r.add(tl(f"Autonomía estimada con la batería llena y este uso: {hours:.1f} h",
                     f"Estimated runtime on a full battery at this usage: {hours:.1f} h"))
            if hours < 1.0 and cpu < 50:
                r.problem(tl("Autonomía muy baja con poco uso: batería muy gastada o consumo anormal.",
                             "Very low runtime under light use: worn battery or abnormal power draw."), WARN)
        r.add(tl("Ojo: si otras pruebas estaban en marcha, el consumo sale más alto que con uso normal.",
                 "Note: if other tests were running, the draw is higher than in normal use."))
    else:
        pcts = [s["percent"] for s in dlg.samples if s.get("percent") is not None]
        if len(pcts) > 1:
            r.add(tl(f"Bajada de carga: {pcts[0] - pcts[-1]:.0f} % en {seconds} s", f"Charge drop: {pcts[0] - pcts[-1]:.0f} % in {seconds} s"))
    if dlg.after_plug:
        last = dlg.after_plug[-1]
        charging = any(s.get("charging") or (s.get("charge") or 0) > 0 for s in dlg.after_plug)
        pct = last.get("percent") or 0
        if charging:
            rate = max((s.get("charge") or 0) for s in dlg.after_plug)
            r.add(tl("Cargador: carga correctamente", "Charger: charging correctly") + (f" ({rate / 1000:.1f} W)" if rate else ""))
        elif pct >= 95:
            r.add(tl("Cargador conectado; la batería ya está casi llena.", "Charger connected; battery almost full."))
        elif pct >= 55:
            r.problem(tl(f"Enchufado pero no carga al {pct:.0f} %. Puede ser un límite de carga activado (modo cuidado de batería) "
                         "o un cargador/batería defectuoso.",
                         f"Plugged in but not charging at {pct:.0f} %. It may be a charge limit (battery care mode) "
                         "or a faulty charger/battery."), WARN)
        else:
            r.problem(tl("Enchufado pero la batería no carga: cargador, conector o batería defectuosos.",
                         "Plugged in but the battery doesn't charge: faulty charger, connector or battery."), FAIL)
    else:
        r.add(tl("No se comprobó la carga (no se volvió a enchufar).", "Charging not checked (charger not plugged back)."))
    return r.finish()


GUIDED2_TESTS = {
    "touch": test_touch,
    "brightness": test_brightness,
    "video_out": test_video_out,
    "headphones": test_headphones,
    "power": test_power,
}
