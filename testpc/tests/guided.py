"""Pruebas guiadas: el programa muestra o reproduce algo y el usuario confirma si funciona."""

import math
import os
import struct
import sys
import tempfile
import time
import wave

import numpy as np
import psutil
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QRect, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter
from PySide6.QtMultimedia import (QAudio, QAudioFormat, QAudioSink, QAudioSource, QCamera,
                                  QMediaCaptureSession, QMediaDevices, QSoundEffect)
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QMessageBox, QProgressBar, QPushButton, QVBoxLayout,
                               QWidget)

from ..i18n import t, tl
from ..platform_utils import IS_WINDOWS
from . import diskio
from .base import FAIL, OK, SKIP, WARN, TestResult


def ask(parent, text, title="") -> bool | None:
    """Pregunta Sí/No/Saltar. Devuelve True, False o None (saltar)."""
    box = QMessageBox(parent)
    box.setWindowTitle(title or "TestPC")
    box.setText(text)
    box.setIcon(QMessageBox.Question)
    yes = box.addButton(t("yes"), QMessageBox.YesRole)
    no = box.addButton(t("no"), QMessageBox.NoRole)
    box.addButton(t("skip"), QMessageBox.RejectRole)
    box.exec()
    if box.clickedButton() is yes:
        return True
    if box.clickedButton() is no:
        return False
    return None


def info(parent, text, title=""):
    box = QMessageBox(parent)
    box.setWindowTitle(title or "TestPC")
    box.setText(text)
    box.setIcon(QMessageBox.Information)
    box.addButton("OK", QMessageBox.AcceptRole)
    box.exec()


# ---------------------------------------------------------------------------
# Pantalla
# ---------------------------------------------------------------------------

class ScreenPattern(QDialog):
    PATTERNS = ["black", "white", "red", "green", "blue", "gray", "grad_gray", "grad_color", "checker", "border"]

    def __init__(self, screen):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.idx = 0
        self.hint = True
        self.setCursor(Qt.BlankCursor)
        self.setGeometry(screen.geometry())
        self.aborted = False
        QTimer.singleShot(2500, self._hide_hint)

    def _hide_hint(self):
        self.hint = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        r = self.rect()
        name = self.PATTERNS[self.idx]
        solid = {"black": Qt.black, "white": Qt.white, "red": Qt.red, "green": Qt.green, "blue": Qt.blue,
                 "gray": QColor(128, 128, 128)}
        if name in solid:
            p.fillRect(r, solid[name])
        elif name == "grad_gray":
            g = QLinearGradient(0, 0, r.width(), 0)
            g.setColorAt(0, Qt.black)
            g.setColorAt(1, Qt.white)
            p.fillRect(r, g)
        elif name == "grad_color":
            g = QLinearGradient(0, 0, r.width(), 0)
            for i, c in enumerate([Qt.red, Qt.yellow, Qt.green, Qt.cyan, Qt.blue, Qt.magenta, Qt.red]):
                g.setColorAt(i / 6, c)
            p.fillRect(r, g)
            g2 = QLinearGradient(0, 0, 0, r.height())
            g2.setColorAt(0, QColor(255, 255, 255, 0))
            g2.setColorAt(1, QColor(0, 0, 0, 255))
            p.fillRect(r, g2)
        elif name == "checker":
            p.fillRect(r, Qt.black)
            size = 2
            img_row = QColor(255, 255, 255)
            for y in range(0, r.height(), size * 2):
                for x in range(0, r.width(), size * 2):
                    p.fillRect(x, y, size, size, img_row)
                    p.fillRect(x + size, y + size, size, size, img_row)
        elif name == "border":
            p.fillRect(r, QColor(40, 40, 40))
            p.setPen(Qt.white)
            p.drawRect(r.adjusted(0, 0, -1, -1))
            p.setPen(QColor(255, 80, 80))
            p.drawLine(r.topLeft(), r.bottomRight())
            p.drawLine(r.topRight(), r.bottomLeft())
            p.setPen(Qt.white)
            p.setFont(QFont("Segoe UI", 18))
            p.drawText(r, Qt.AlignCenter, tl("Deberías ver el borde blanco completo en los 4 lados",
                                             "You should see the full white border on all 4 sides"))
        if self.hint:
            p.setPen(Qt.gray if name not in ("white", "gray") else Qt.black)
            p.setFont(QFont("Segoe UI", 14))
            p.drawText(r.adjusted(0, 0, 0, -30), Qt.AlignBottom | Qt.AlignHCenter,
                       f"{self.idx + 1}/{len(self.PATTERNS)} · " + tl("Clic o Espacio: siguiente · Esc: salir",
                                                                      "Click or Space: next · Esc: exit"))

    def advance(self):
        self.idx += 1
        if self.idx >= len(self.PATTERNS):
            self.accept()
        else:
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton and self.idx > 0:
            self.idx -= 1
            self.update()
        else:
            self.advance()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.aborted = True
            self.reject()
        elif e.key() in (Qt.Key_Left, Qt.Key_Backspace) and self.idx > 0:
            self.idx -= 1
            self.update()
        else:
            self.advance()


def test_screen(parent) -> TestResult:
    r = TestResult("screen")
    info(parent, t("screen_intro"), t("t_screen"))
    screens = QApplication.screens()
    for i, screen in enumerate(screens):
        if len(screens) > 1:
            info(parent, tl(f"Pantalla {i + 1} de {len(screens)}: {screen.name()}", f"Screen {i + 1} of {len(screens)}: {screen.name()}"))
        dlg = ScreenPattern(screen)
        dlg.showFullScreen()
        dlg.exec()
        g = screen.geometry()
        r.add(tl(f"Pantalla {screen.name()}: {g.width()}x{g.height()} (escala {screen.devicePixelRatio():.2f}) · {screen.refreshRate():.0f} Hz",
                 f"Screen {screen.name()}: {g.width()}x{g.height()} (scale {screen.devicePixelRatio():.2f}) · {screen.refreshRate():.0f} Hz"))
        if dlg.aborted:
            r.add(tl("Prueba interrumpida con Esc.", "Test interrupted with Esc."))
    pixels = ask(parent, t("screen_q_pixels"), t("t_screen"))
    bleed = ask(parent, t("screen_q_bleed"), t("t_screen"))
    grad = ask(parent, t("screen_q_gradient"), t("t_screen"))
    if pixels is None and bleed is None and grad is None:
        r.status = SKIP
        return r.finish()
    r.status = OK
    if pixels:
        r.problem(tl("El usuario ha visto píxeles muertos o atascados.", "User saw dead or stuck pixels."), WARN)
    if bleed:
        r.problem(tl("Manchas, zonas claras o franjas en la pantalla.", "Stains, bright areas or lines on the screen."), FAIL)
    if grad is False:
        r.problem(tl("Degradados con saltos de color (pantalla de pocos colores o mal calibrada).",
                     "Gradients show banding (low-colour or poorly calibrated panel)."), WARN)
    return r.finish()


# ---------------------------------------------------------------------------
# Altavoces
# ---------------------------------------------------------------------------

def _write_wav(path, left, right, rate=44100):
    data = np.stack([left, right], axis=1)
    data = (np.clip(data, -1, 1) * 30000).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


def _make_sounds(folder):
    rate = 44100
    tt = np.arange(int(rate * 1.6)) / rate
    env = np.minimum(1, np.minimum(tt * 20, (tt[-1] - tt) * 20))
    beep = 0.6 * np.sin(2 * np.pi * 880 * tt) * env * (np.sin(2 * np.pi * 3 * tt) > -0.3)
    silence = np.zeros_like(beep)
    files = {}
    files["left"] = os.path.join(folder, "left.wav")
    _write_wav(files["left"], beep, silence)
    files["right"] = os.path.join(folder, "right.wav")
    _write_wav(files["right"], silence, beep)
    dur = 8.0
    ts = np.arange(int(rate * dur)) / rate
    f0, f1 = 40.0, 16000.0
    k = math.log(f1 / f0) / dur
    phase = 2 * np.pi * f0 * (np.exp(k * ts) - 1) / k
    env = np.minimum(1, np.minimum(ts * 10, (dur - ts) * 10))
    sweep = 0.5 * np.sin(phase) * env
    files["sweep"] = os.path.join(folder, "sweep.wav")
    _write_wav(files["sweep"], sweep, sweep)
    return files


class SoundStep(QDialog):
    def __init__(self, parent, wav, question):
        super().__init__(parent)
        self.setWindowTitle(t("t_audio"))
        self.answer = None
        self.effect = QSoundEffect(self)
        self.effect.setSource(QUrl.fromLocalFile(wav))
        self.effect.setVolume(1.0)
        lay = QVBoxLayout(self)
        out = QMediaDevices.defaultAudioOutput()
        lay.addWidget(QLabel(tl("Salida: ", "Output: ") + out.description()))
        q = QLabel(question)
        q.setWordWrap(True)
        q.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(q)
        row = QHBoxLayout()
        replay = QPushButton(t("audio_replay"))
        replay.clicked.connect(self.play)
        row.addWidget(replay)
        row.addStretch()
        for label, val in ((t("yes"), True), (t("no"), False), (t("skip"), None)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, v=val: self._answer(v))
            row.addWidget(b)
        lay.addLayout(row)
        self.resize(460, 160)
        QTimer.singleShot(400, self.play)

    def play(self):
        self.effect.stop()
        self.effect.play()

    def _answer(self, v):
        self.answer = v
        self.effect.stop()
        self.accept()


def test_audio(parent) -> TestResult:
    r = TestResult("audio")
    if not QMediaDevices.audioOutputs():
        r.problem(t("audio_no_output"), FAIL)
        return r.finish()
    info(parent, t("audio_intro"), t("t_audio"))
    folder = tempfile.mkdtemp(prefix="testpc_")
    files = _make_sounds(folder)
    answers = {}
    for key, q in (("left", t("audio_left")), ("right", t("audio_right")), ("sweep", t("audio_sweep"))):
        dlg = SoundStep(parent, files[key], q)
        dlg.exec()
        answers[key] = dlg.answer
    for f in files.values():
        try:
            os.remove(f)
        except OSError:
            pass
    r.add(tl("Salida: ", "Output: ") + QMediaDevices.defaultAudioOutput().description())
    if all(v is None for v in answers.values()):
        r.status = SKIP
        return r.finish()
    r.status = OK
    if answers["left"] is False:
        r.problem(tl("El altavoz izquierdo no suena bien (o los canales están invertidos).",
                     "The left speaker doesn't work properly (or channels are swapped)."), FAIL)
    if answers["right"] is False:
        r.problem(tl("El altavoz derecho no suena bien (o los canales están invertidos).",
                     "The right speaker doesn't work properly (or channels are swapped)."), FAIL)
    if answers["sweep"] is False:
        r.problem(tl("Vibraciones o ruidos en el barrido: posible altavoz dañado.",
                     "Rattles or noise in the sweep: possibly damaged speaker."), WARN)
    for k in ("left", "right", "sweep"):
        r.add(f"{k}: " + {True: t("yes"), False: t("no"), None: t("skip")}[answers[k]])
    return r.finish()


# ---------------------------------------------------------------------------
# Micrófono
# ---------------------------------------------------------------------------

class MicDialog(QDialog):
    SECONDS = 4

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_mic"))
        self.data = QByteArray()
        self.peak = 0
        self.source = self.sink = self.io = self.buffer = None
        self.devices = QMediaDevices.audioInputs()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(t("mic_intro"), wordWrap=True))
        row = QHBoxLayout()
        row.addWidget(QLabel(t("mic_device")))
        self.combo = QComboBox()
        default = QMediaDevices.defaultAudioInput()
        for i, d in enumerate(self.devices):
            self.combo.addItem(d.description())
            if d.id() == default.id():
                self.combo.setCurrentIndex(i)
        row.addWidget(self.combo, 1)
        lay.addLayout(row)
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        lay.addWidget(self.level)
        self.status = QLabel("")
        lay.addWidget(self.status)
        self.rec_btn = QPushButton(t("mic_record"))
        self.rec_btn.clicked.connect(self.record)
        lay.addWidget(self.rec_btn)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._read)
        self.results = []  # (dispositivo, pico)
        self.resize(480, 200)

    def _format(self, dev):
        fmt = QAudioFormat()
        fmt.setSampleRate(44100)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Int16)
        if not dev.isFormatSupported(fmt):
            fmt = dev.preferredFormat()
            fmt.setSampleFormat(QAudioFormat.Int16)
        return fmt

    def record(self):
        dev = self.devices[self.combo.currentIndex()]
        self.fmt = self._format(dev)
        self.data = QByteArray()
        self.peak = 0
        self.source = QAudioSource(dev, self.fmt, self)
        self.io = self.source.start()
        self.started = time.time()
        self.rec_btn.setEnabled(False)
        self.status.setText(t("mic_recording"))
        self.timer.start(50)

    def _read(self):
        if self.io is None:
            return
        chunk = self.io.readAll()
        if chunk.size():
            self.data.append(chunk)
            arr = np.frombuffer(bytes(chunk), dtype="<i2")
            if arr.size:
                p = int(np.abs(arr.astype(np.int32)).max())
                self.peak = max(self.peak, p)
                self.level.setValue(min(100, int(p * 100 / 20000)))
        if time.time() - self.started >= self.SECONDS:
            self.timer.stop()
            self.source.stop()
            self.io = None
            self.playback()

    def playback(self):
        self.status.setText(t("mic_playing"))
        self.buffer = QBuffer(self)
        self.buffer.setData(self.data)
        self.buffer.open(QIODevice.ReadOnly)
        self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), self.fmt, self)
        self.sink.stateChanged.connect(self._sink_state)
        self.sink.start(self.buffer)

    def _sink_state(self, state):
        if state == QAudio.IdleState:
            self.sink.stop()
            dev = self.devices[self.combo.currentIndex()].description()
            ans = ask(self, t("mic_q"), t("t_mic"))
            self.results.append((dev, self.peak, ans))
            self.status.setText("")
            self.rec_btn.setEnabled(True)
            self.rec_btn.setText(tl("Grabar otra vez / otro micrófono", "Record again / another microphone"))
            if ans is not None:
                self.accept()


def test_mic(parent) -> TestResult:
    r = TestResult("mic")
    if not QMediaDevices.audioInputs():
        r.problem(t("mic_none"), WARN)
        return r.finish()
    dlg = MicDialog(parent)
    dlg.exec()
    if not dlg.results:
        r.status = SKIP
        return r.finish()
    r.status = OK
    dev, peak, ans = dlg.results[-1]
    r.add(tl(f"{dev}: nivel máximo {peak * 100 / 32767:.0f} %", f"{dev}: peak level {peak * 100 / 32767:.0f} %"))
    if peak < 300:
        r.problem(tl("El micrófono no capta sonido (silencio total).", "The microphone picks up no sound (total silence)."), FAIL)
    if ans is False:
        r.problem(tl("La grabación no se oye con claridad.", "The recording isn't clear."), WARN)
    return r.finish()


# ---------------------------------------------------------------------------
# Webcam
# ---------------------------------------------------------------------------

class CameraDialog(QDialog):
    def __init__(self, parent, device):
        super().__init__(parent)
        self.setWindowTitle(f'{t("t_webcam")} · {device.description()}')
        self.answer = None
        self.error = ""
        lay = QVBoxLayout(self)
        best = max(device.videoFormats(), key=lambda f: f.resolution().width() * f.resolution().height(), default=None)
        self.res = f"{best.resolution().width()}x{best.resolution().height()}" if best else "?"
        lay.addWidget(QLabel(f'<b>{device.description()}</b> · {t("cam_resolution", res=self.res)}'))
        lay.addWidget(QLabel(t("cam_intro"), wordWrap=True))
        self.video = QVideoWidget()
        self.video.setMinimumSize(640, 360)
        lay.addWidget(self.video, 1)
        self.session = QMediaCaptureSession(self)
        self.camera = QCamera(device, self)
        if best:
            self.camera.setCameraFormat(best)
        self.camera.errorOccurred.connect(lambda _e, s: setattr(self, "error", s))
        self.session.setCamera(self.camera)
        self.session.setVideoOutput(self.video)
        self.camera.start()
        q = QLabel(t("cam_q"))
        q.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(q)
        row = QHBoxLayout()
        row.addStretch()
        for label, val in ((t("yes"), True), (t("no"), False), (t("skip"), None)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, v=val: self._answer(v))
            row.addWidget(b)
        lay.addLayout(row)
        self.resize(760, 560)

    def _answer(self, v):
        self.answer = v
        self.camera.stop()
        self.accept()


def test_webcam(parent) -> TestResult:
    r = TestResult("webcam")
    cams = QMediaDevices.videoInputs()
    if not cams:
        r.problem(t("cam_none"), WARN)
        r.add(tl("Si el portátil tiene cámara, puede estar desactivada en la BIOS, con una tapa física o sin controlador.",
                 "If the laptop has a camera, it may be disabled in BIOS, covered or missing its driver."))
        return r.finish()
    any_answer = False
    for dev in cams:
        dlg = CameraDialog(parent, dev)
        dlg.exec()
        line = f"{dev.description()} · {dlg.res}"
        if dlg.error:
            line += f" · {dlg.error}"
        r.add(line)
        if dlg.answer is None:
            continue
        any_answer = True
        r.worsen(OK)
        if dlg.answer is False:
            r.problem(tl(f"La cámara «{dev.description()}» no se ve correctamente.", f"Camera \"{dev.description()}\" doesn't work properly."), FAIL)
    if not any_answer:
        r.status = SKIP
    return r.finish()


# ---------------------------------------------------------------------------
# Teclado
# ---------------------------------------------------------------------------

# (etiqueta, código de exploración de Windows, ancho relativo, opcional)
_KB_ROWS = [
    [("Esc", 0x01, 1)] + [(f"F{i + 1}", sc, 1) for i, sc in enumerate(
        [0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43, 0x44, 0x57, 0x58])],
    [("º", 0x29, 1)] + [(c, 0x02 + i, 1) for i, c in enumerate("1234567890")] + [("'", 0x0C, 1), ("¡", 0x0D, 1), ("⌫", 0x0E, 2)],
    [("Tab", 0x0F, 1.5)] + [(c, 0x10 + i, 1) for i, c in enumerate("QWERTYUIOP")] + [("`", 0x1A, 1), ("+", 0x1B, 1), ("Intro", 0x1C, 1.5)],
    [("Bloq Mayús", 0x3A, 1.75)] + [(c, 0x1E + i, 1) for i, c in enumerate("ASDFGHJKL")] + [("Ñ", 0x27, 1), ("´", 0x28, 1), ("Ç", 0x2B, 1.25)],
    [("⇧", 0x2A, 1.25), ("<", 0x56, 1)] + [(c, 0x2C + i, 1) for i, c in enumerate("ZXCVBNM")] + [(",", 0x33, 1), (".", 0x34, 1), ("-", 0x35, 1), ("⇧", 0x36, 2.25)],
    [("Ctrl", 0x1D, 1.25), ("Win", 0x15B, 1.25), ("Alt", 0x38, 1.25), (tl("Espacio", "Space"), 0x39, 5.5),
     ("AltGr", 0x138, 1.25), ("Menú", 0x15D, 1.25), ("Ctrl", 0x11D, 1.25)],
    [("Insert", 0x152, 1), ("Supr", 0x153, 1), ("Inicio", 0x147, 1), ("Fin", 0x14F, 1), ("RePág", 0x149, 1),
     ("AvPág", 0x151, 1), ("", None, 0.5), ("←", 0x14B, 1), ("↑", 0x148, 1), ("↓", 0x150, 1), ("→", 0x14D, 1)],
]
# Teclado numérico (opcional: muchos portátiles no lo tienen)
_KB_NUMPAD = [("Bloq Num", 0x145), ("/", 0x135), ("*", 0x37), ("-", 0x4A), ("7", 0x47), ("8", 0x48), ("9", 0x49),
              ("+", 0x4E), ("4", 0x4B), ("5", 0x4C), ("6", 0x4D), ("1", 0x4F), ("2", 0x50), ("3", 0x51),
              ("0", 0x52), (".", 0x53), ("Intro", 0x11C)]
# Teclas especiales (multimedia, volumen...): se detectan por la tecla de Qt, no por el código
_KB_SPECIAL = [("Vol −", Qt.Key_VolumeDown), ("Vol +", Qt.Key_VolumeUp), ("Silencio", Qt.Key_VolumeMute),
               ("▶❚❚", Qt.Key_MediaPlay), ("⏮", Qt.Key_MediaPrevious), ("⏭", Qt.Key_MediaNext), ("⏹", Qt.Key_MediaStop),
               ("Calc", Qt.Key_Calculator), ("Correo", Qt.Key_LaunchMail), ("Web", Qt.Key_HomePage),
               ("Mic off", Qt.Key_MicMute), ("Bloq Despl", Qt.Key_ScrollLock), ("Impr Pant", Qt.Key_Print), ("Pausa", Qt.Key_Pause)]
# En Linux (X11/Wayland) el código es el de Windows + 8, salvo las teclas extendidas
_LINUX_EXT = {0x15B: 133, 0x138: 108, 0x15D: 135, 0x11D: 105, 0x14B: 113, 0x148: 111, 0x150: 116, 0x14D: 114,
              0x152: 118, 0x153: 119, 0x147: 110, 0x14F: 115, 0x149: 112, 0x151: 117, 0x135: 106, 0x11C: 104, 0x145: 77}


def _native_to_win(sc: int) -> int:
    if IS_WINDOWS:
        return sc
    for win, lin in _LINUX_EXT.items():
        if sc == lin:
            return win
    return sc - 8


class KeyboardDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_keyboard"))
        self.keys = {}       # scancode -> [QLabel]
        self.required = set()
        self.pressed = set()
        lay = QVBoxLayout(self)
        intro = QLabel(t("kb_intro"))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        board = QFrame()
        grid = QVBoxLayout(board)
        grid.setSpacing(4)
        for row in _KB_ROWS:
            h = QHBoxLayout()
            h.setSpacing(4)
            for label, sc, width in row:
                if sc is None:
                    h.addSpacing(int(width * 46))
                    continue
                h.addWidget(self._key(label, sc, width), int(width * 100))
                self.required.add(sc)
            grid.addLayout(h)
        lay.addWidget(board)
        lay.addWidget(QLabel(tl("Teclado numérico (si lo tiene):", "Numeric keypad (if present):")))
        h = QHBoxLayout()
        h.setSpacing(4)
        for label, sc in _KB_NUMPAD:
            h.addWidget(self._key(label, sc, 1))
        lay.addLayout(h)
        lay.addWidget(QLabel(tl("Teclas especiales y multimedia (si las tiene; las de Fn+brillo se prueban en «Brillo»):",
                                "Special and media keys (if present; Fn+brightness keys are tested in \"Brightness\"):")))
        h = QHBoxLayout()
        h.setSpacing(4)
        self.special = {}
        for label, key in _KB_SPECIAL:
            lab = QLabel(label)
            lab.setAlignment(Qt.AlignCenter)
            lab.setMinimumSize(52, 34)
            lab.setStyleSheet("QLabel{border:1px dashed #888;border-radius:5px;padding:2px;}")
            self.special[int(key.value if hasattr(key, "value") else key)] = lab
            h.addWidget(lab)
        lay.addLayout(h)
        self.special_hit = set()
        self.count = QLabel()
        self.count.setStyleSheet("font-size: 14px; font-weight: 600;")
        lay.addWidget(self.count)
        self.last = QLabel("")
        lay.addWidget(self.last)
        row = QHBoxLayout()
        row.addStretch()
        done = QPushButton(t("finish"))
        done.setFocusPolicy(Qt.NoFocus)
        done.clicked.connect(self.accept)
        row.addWidget(done)
        lay.addLayout(row)
        self._update()
        QApplication.instance().installEventFilter(self)

    def _key(self, label, sc, width):
        lab = QLabel(label)
        lab.setAlignment(Qt.AlignCenter)
        lab.setMinimumSize(int(38 * width), 38)
        lab.setProperty("kb", "off")
        lab.setStyleSheet("QLabel{border:1px solid #888;border-radius:5px;padding:2px;}")
        self.keys.setdefault(sc, []).append(lab)
        return lab

    def _update(self):
        n = len(self.pressed & self.required)
        self.count.setText(t("kb_count", n=n, total=len(self.required)))

    def eventFilter(self, obj, ev):
        if ev.type() in (ev.Type.KeyPress, ev.Type.ShortcutOverride) and self.isVisible():
            if ev.type() == ev.Type.KeyPress:
                sc = _native_to_win(ev.nativeScanCode())
                self.last.setText(tl(f"Última tecla: {ev.text() or ev.key()} (código {sc:#x})",
                                     f"Last key: {ev.text() or ev.key()} (code {sc:#x})"))
                lab = self.special.get(int(ev.key()))
                if lab is not None:
                    self.special_hit.add(lab.text())
                    lab.setStyleSheet("QLabel{border:1px solid #2e7d32;border-radius:5px;padding:2px;"
                                      "background:#43a047;color:white;font-weight:600;}")
                for lab in self.keys.get(sc, []):
                    lab.setStyleSheet("QLabel{border:1px solid #2e7d32;border-radius:5px;padding:2px;"
                                      "background:#43a047;color:white;font-weight:600;}")
                    self.pressed.add(sc)
                self._update()
            return True
        return super().eventFilter(obj, ev)

    def done(self, code):
        QApplication.instance().removeEventFilter(self)
        super().done(code)


def test_keyboard(parent) -> TestResult:
    r = TestResult("keyboard")
    dlg = KeyboardDialog(parent)
    dlg.resize(900, 420)
    dlg.exec()
    n = len(dlg.pressed & dlg.required)
    total = len(dlg.required)
    r.add(t("kb_count", n=n, total=total))
    if n == 0:
        r.status = SKIP
        return r.finish()
    ans = ask(parent, t("kb_q"), t("t_keyboard"))
    r.status = OK
    if ans is False:
        r.problem(tl("Hay teclas que no responden.", "Some keys don't respond."), FAIL)
    missing = [lab.text() for sc, labs in dlg.keys.items() if sc in dlg.required and sc not in dlg.pressed for lab in labs[:1]]
    if dlg.special_hit:
        r.add(tl("Teclas especiales que funcionan: ", "Working special keys: ") + ", ".join(sorted(dlg.special_hit)))
    if missing and n < total:
        r.add(tl("No pulsadas o no detectadas: ", "Not pressed or not detected: ") + " ".join(missing))
    r.score = 100 if ans is not False else 20
    return r.finish()


# ---------------------------------------------------------------------------
# Ratón / touchpad
# ---------------------------------------------------------------------------

class MouseArea(QFrame):
    hit = Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(560, 260)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet("QFrame{border:2px dashed #888;border-radius:10px;}")
        lab = QLabel(t("mouse_area"), self)
        lab.setAlignment(Qt.AlignCenter)
        lab.setStyleSheet("border:none;font-size:16px;color:#888;")
        lab.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay = QVBoxLayout(self)
        lay.addWidget(lab)
        self.setContextMenuPolicy(Qt.PreventContextMenu)

    def mousePressEvent(self, e):
        self.hit.emit({Qt.LeftButton: "left", Qt.RightButton: "right", Qt.MiddleButton: "middle",
                       Qt.BackButton: "back", Qt.ForwardButton: "forward"}.get(e.button(), "other"))

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.hit.emit("double")

    def wheelEvent(self, e):
        self.hit.emit("wheel_up" if e.angleDelta().y() > 0 else "wheel_down")


class MouseDialog(QDialog):
    ITEMS = ["left", "right", "middle", "double", "wheel_up", "wheel_down"]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_mouse"))
        self.got = set()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(t("mouse_intro"), wordWrap=True))
        area = MouseArea()
        area.hit.connect(self._hit)
        lay.addWidget(area, 1)
        row = QHBoxLayout()
        self.labels = {}
        for key in self.ITEMS:
            lab = QLabel(t(f"mouse_{key}"))
            lab.setAlignment(Qt.AlignCenter)
            lab.setStyleSheet("border:1px solid #888;border-radius:5px;padding:6px;")
            self.labels[key] = lab
            row.addWidget(lab)
        lay.addLayout(row)
        b = QPushButton(t("finish"))
        b.clicked.connect(self.accept)
        lay.addWidget(b, alignment=Qt.AlignRight)

    def _hit(self, key):
        self.got.add(key)
        if key in self.labels:
            self.labels[key].setStyleSheet("border:1px solid #2e7d32;border-radius:5px;padding:6px;background:#43a047;color:white;")


def test_mouse(parent) -> TestResult:
    r = TestResult("mouse")
    dlg = MouseDialog(parent)
    dlg.resize(700, 420)
    dlg.exec()
    if not dlg.got:
        r.status = SKIP
        return r.finish()
    r.status = OK
    for key in MouseDialog.ITEMS:
        ok = key in dlg.got
        r.add(f'{t("mouse_" + key)}: {"✔" if ok else "✘"}')
        if not ok:
            # El clic central falta en muchos touchpads: solo aviso leve
            r.problem(tl(f"No detectado: {t('mouse_' + key)}", f"Not detected: {t('mouse_' + key)}"),
                      WARN if key in ("middle", "double") else FAIL)
    if r.status == WARN and dlg.got >= {"left", "right", "wheel_up", "wheel_down"}:
        r.score = 85
    return r.finish()


# ---------------------------------------------------------------------------
# Puertos USB y tarjetas SD
# ---------------------------------------------------------------------------

def _removable_roots():
    roots = set()
    for p in psutil.disk_partitions(all=False):
        if IS_WINDOWS:
            if "removable" in p.opts or "cdrom" in p.opts:
                if "cdrom" not in p.opts:
                    roots.add(p.mountpoint)
        elif p.mountpoint.startswith(("/media/", "/run/media/", "/Volumes/")):
            roots.add(p.mountpoint)
    return roots


class SpeedWorker(QThread):
    done = Signal(dict)

    def __init__(self, root):
        super().__init__()
        self.root = root

    def run(self):
        try:
            res = diskio.seq_speed(self.root, 64)
            res["root"] = self.root
        except Exception as e:  # noqa: BLE001
            res = {"error": str(e), "root": self.root}
        self.done.emit(res)


class UsbDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("t_usb"))
        self.port = 1
        self.results = []   # dicts con port, label, write, read, error
        self.baseline = _removable_roots()
        self.testing = None
        self.worker = None
        lay = QVBoxLayout(self)
        intro = QLabel(t("usb_intro") + "\n" + tl("También sirve para tarjetas SD en el lector del equipo.",
                                                     "Also works for SD cards in the computer's reader."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        if self.baseline:
            lay.addWidget(QLabel(tl(f"Ya conectados (no se prueban): {', '.join(sorted(self.baseline))}. Quítalos y vuelve a ponerlos para probarlos.",
                                    f"Already connected (not tested): {', '.join(sorted(self.baseline))}. Unplug and replug to test them."), wordWrap=True))
        row = QHBoxLayout()
        row.addWidget(QLabel(t("usb_label")))
        self.label_edit = QLineEdit()
        row.addWidget(self.label_edit, 1)
        lay.addLayout(row)
        self.state = QLabel()
        self.state.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.state)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        bad = QPushButton(t("usb_failed_port"))
        bad.clicked.connect(self._bad_port)
        row.addWidget(bad)
        row.addStretch()
        fin = QPushButton(t("finish"))
        fin.clicked.connect(self.accept)
        row.addWidget(fin)
        lay.addLayout(row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(1000)
        self._waiting()
        self.resize(620, 420)

    def _waiting(self):
        self.state.setText(t("usb_waiting", n=self.port))

    def _label(self):
        return self.label_edit.text().strip() or tl(f"Puerto {self.port}", f"Port {self.port}")

    def _bad_port(self):
        self.results.append({"port": self.port, "label": self._label(), "error": t("usb_failed_port")})
        self.list.addItem(f"✘ {self._label()}: {t('usb_failed_port')}")
        self.port += 1
        self.label_edit.clear()
        self._waiting()

    def _poll(self):
        now = _removable_roots()
        if self.testing:
            if self.testing not in now and self.worker is None:
                # Pendrive retirado: siguiente puerto
                self.testing = None
                self.baseline = now
                self.port += 1
                self.label_edit.clear()
                self._waiting()
            return
        new = now - self.baseline
        if new:
            self.testing = sorted(new)[0]
            self.state.setText(t("usb_testing", drive=self.testing))
            self.worker = SpeedWorker(self.testing)
            self.worker.done.connect(self._done)
            self.worker.start()
        else:
            self.baseline &= now  # si quitan uno de los que ya estaban, se podrá probar al volver a ponerlo

    def _done(self, res):
        self.worker = None
        item = {"port": self.port, "label": self._label(), **res}
        self.results.append(item)
        if res.get("error"):
            self.list.addItem(f"✘ {self._label()}: " + t("usb_error", err=res["error"]))
        else:
            fast = res["write"] >= 25 or res["read"] >= 60
            kind = t("usb_kind_fast") if fast else t("usb_kind_slow")
            item["kind"] = kind
            self.list.addItem(f"✔ {self._label()} ({self.testing}): " +
                              tl(f"escritura {res['write']:.0f} MB/s, lectura {res['read']:.0f} MB/s · {kind}",
                                 f"write {res['write']:.0f} MB/s, read {res['read']:.0f} MB/s · {kind}"))
        self.state.setText(t("usb_unplug"))

    def done(self, code):
        self.timer.stop()
        if self.worker:
            self.worker.wait(30000)
        super().done(code)


def test_usb(parent) -> TestResult:
    r = TestResult("usb")
    dlg = UsbDialog(parent)
    dlg.exec()
    if not dlg.results:
        r.status = SKIP
        r.add(tl("No se ha probado ningún puerto.", "No port was tested."))
        return r.finish()
    r.status = OK
    for res in dlg.results:
        if res.get("error"):
            r.problem(f'{res["label"]}: {res["error"]}', FAIL)
        else:
            r.add(tl(f'{res["label"]}: escritura {res["write"]:.0f} MB/s · lectura {res["read"]:.0f} MB/s · {res.get("kind", "")}',
                     f'{res["label"]}: write {res["write"]:.0f} MB/s · read {res["read"]:.0f} MB/s · {res.get("kind", "")}'))
    r.add(tl("La velocidad depende también del pendrive: usa siempre el mismo para comparar puertos.",
             "Speed also depends on the stick: always use the same one to compare ports."))
    return r.finish()


GUIDED_TESTS = {
    "screen": test_screen,
    "audio": test_audio,
    "mic": test_mic,
    "webcam": test_webcam,
    "keyboard": test_keyboard,
    "mouse": test_mouse,
    "usb": test_usb,
}
