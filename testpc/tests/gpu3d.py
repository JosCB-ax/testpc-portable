"""Prueba 3D de la tarjeta gráfica con OpenGL: puntuación, temperatura y detección de fallos de imagen."""

import array
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QSurfaceFormat
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject, QOpenGLShader, QOpenGLShaderProgram,
                              QOpenGLVertexArrayObject)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QPushButton, QVBoxLayout

from .. import sensors
from ..i18n import t, tl
from .base import FAIL, OK, SKIP, WARN, TestResult

GL_COLOR_BUFFER_BIT = 0x4000
GL_TRIANGLES = 0x0004
GL_RENDERER, GL_VENDOR, GL_VERSION = 0x1F01, 0x1F00, 0x1F02
GL_BLEND, GL_ONE = 0x0BE2, 1
GL_FLOAT = 0x1406

VERT = """
attribute highp vec2 pos;
varying highp vec2 uv;
void main() { uv = pos * 0.5 + 0.5; gl_Position = vec4(pos, 0.0, 1.0); }
"""

# Fractal de Mandelbulb por raymarching: mucho cálculo por píxel, resultado determinista
FRAG = """
#ifdef GL_ES
precision highp float;
#endif
varying highp vec2 uv;
uniform float time;
uniform vec2 res;
uniform float layer;

float de(vec3 p) {
    vec3 z = p; float dr = 1.0; float r = 0.0;
    float power = 8.0 + 0.5 * sin(time * 0.3);
    for (int i = 0; i < 8; i++) {
        r = length(z);
        if (r > 2.0) break;
        float theta = acos(clamp(z.z / r, -1.0, 1.0)) * power;
        float phi = atan(z.y, z.x) * power;
        dr = pow(r, power - 1.0) * power * dr + 1.0;
        z = pow(r, power) * vec3(sin(theta) * cos(phi), sin(phi) * sin(theta), cos(theta)) + p;
    }
    return 0.5 * log(r) * r / dr;
}

void main() {
    vec2 q = (uv * 2.0 - 1.0) * vec2(res.x / res.y, 1.0);
    float a = time * 0.4 + layer * 0.01;
    vec3 ro = vec3(2.6 * sin(a), 0.6, 2.6 * cos(a));
    vec3 fw = normalize(-ro), rt = normalize(cross(fw, vec3(0.0, 1.0, 0.0))), up = cross(rt, fw);
    vec3 rd = normalize(fw * 1.6 + rt * q.x + up * q.y);
    float d = 0.0, steps = 0.0;
    for (int i = 0; i < 90; i++) {
        float h = de(ro + rd * d);
        if (h < 0.001 || d > 6.0) break;
        d += h; steps += 1.0;
    }
    float g = 1.0 - steps / 90.0;
    vec3 col = d < 6.0 ? vec3(0.25 + 0.75 * g, 0.45 * g + 0.1 * sin(d * 4.0), 0.9 * g * g) : vec3(0.02, 0.03, 0.08) + 0.08 * q.y;
    gl_FragColor = vec4(col / max(1.0, layer + 1.0), 1.0);
}
"""

REF_TIME = 1.234  # fotograma fijo para comparar y detectar fallos de imagen


class GLView(QOpenGLWidget):
    def __init__(self, duration):
        super().__init__()
        self.duration = duration
        self.layers = 1
        self.frames = 0
        self.pixels = 0.0
        self.started = None
        self.last_paint = time.time()
        self.calibrated = False
        self.cal_frames = []
        self.ref_img = None
        self.mismatches = 0
        self.checks = 0
        self.renderer = self.vendor = self.version = ""
        self.error = ""
        self.done = False
        self.last_check = 0

    def initializeGL(self):
        f = self.context().functions()
        try:
            self.renderer = f.glGetString(GL_RENDERER) or ""
            self.vendor = f.glGetString(GL_VENDOR) or ""
            self.version = f.glGetString(GL_VERSION) or ""
        except Exception:
            pass
        self.prog = QOpenGLShaderProgram(self)
        ok = self.prog.addShaderFromSourceCode(QOpenGLShader.Vertex, VERT)
        ok = ok and self.prog.addShaderFromSourceCode(QOpenGLShader.Fragment, FRAG)
        self.prog.bindAttributeLocation("pos", 0)
        ok = ok and self.prog.link()
        if not ok:
            self.error = self.prog.log() or "shader"
            return
        self.vao = QOpenGLVertexArrayObject(self)
        self.vao.create()
        self.vao.bind()
        self.vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        self.vbo.create()
        self.vbo.bind()
        data = array.array("f", [-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1]).tobytes()
        self.vbo.allocate(data, len(data))
        self.prog.bind()
        self.prog.enableAttributeArray(0)
        self.prog.setAttributeBuffer(0, GL_FLOAT, 0, 2, 0)
        self.prog.release()
        self.vao.release()
        self.fbo = None

    def _draw(self, w, h, tval, layers):
        f = self.context().functions()
        f.glViewport(0, 0, w, h)
        f.glClearColor(0, 0, 0, 1)
        f.glClear(GL_COLOR_BUFFER_BIT)
        self.prog.bind()
        self.prog.setUniformValue1f("time", tval)
        self.prog.setUniformValue("res", float(w), float(h))
        self.vao.bind()
        if layers > 1:
            f.glEnable(GL_BLEND)
            f.glBlendFunc(GL_ONE, GL_ONE)
        for i in range(layers):
            self.prog.setUniformValue1f("layer", float(i if layers > 1 else 0))
            f.glDrawArrays(GL_TRIANGLES, 0, 6)
        f.glDisable(GL_BLEND)
        self.vao.release()
        self.prog.release()

    def _check_image(self):
        """Dibuja siempre el mismo fotograma y lo compara con el primero: si cambia, hay fallos de imagen."""
        if self.fbo is None:
            self.fbo = QOpenGLFramebufferObject(256, 256)
        self.fbo.bind()
        self._draw(256, 256, REF_TIME, 1)
        self.context().functions().glFinish()
        img = self.fbo.toImage()
        self.fbo.release()
        self.context().functions().glBindFramebuffer(0x8D40, self.defaultFramebufferObject())
        data = bytes(img.constBits())[: img.sizeInBytes()]
        if self.ref_img is None:
            self.ref_img = data
            return
        self.checks += 1
        diff = sum(1 for a, b in zip(data[::4], self.ref_img[::4]) if abs(a - b) > 8)
        if diff > len(data) // 4 * 0.001:
            self.mismatches += 1

    def paintGL(self):
        if self.error or self.done:
            return
        now = time.time()
        if self.started is None:
            self.started = now
        el = now - self.started
        self.last_paint = now
        dpr = self.devicePixelRatioF()
        w, h = int(self.width() * dpr), int(self.height() * dpr)
        if el - self.last_check > 2.0:
            self.last_check = el
            self._check_image()
        self._draw(w, h, el, self.layers)
        self.context().functions().glFinish()
        frame_t = time.time() - now
        if not self.calibrated:
            # Sube las capas hasta que cada fotograma tarde unos 25 ms, para que la GPU trabaje a fondo
            self.cal_frames.append(frame_t)
            if len(self.cal_frames) >= 5:
                avg = sum(self.cal_frames[-5:]) / 5
                if avg < 0.025 and self.layers < 64:
                    self.layers *= 2
                    self.cal_frames = []
                else:
                    self.calibrated = True
                    self.started = time.time()
                    self.last_check = 0
        else:
            self.frames += 1
            self.pixels += w * h * self.layers
        if self.calibrated and el >= self.duration:
            self.done = True
        else:
            self.update()

    def score(self):
        el = max(time.time() - (self.started or time.time()), 1e-3)
        return self.pixels / el / 1e6, self.frames / el


class Gpu3DDialog(QDialog):
    def __init__(self, parent, duration):
        super().__init__(parent)
        self.setWindowTitle(t("t_gpu3d"))
        self.duration = duration
        self.series = []
        lay = QVBoxLayout(self)
        self.info = QLabel(tl("Prueba 3D en curso: no cierres la ventana. Fíjate si aparecen puntos, rayas o parpadeos raros.",
                              "3D test running: don't close the window. Watch for odd dots, lines or flickering."))
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.view = GLView(duration)
        self.view.setMinimumSize(960, 540)
        lay.addWidget(self.view, 1)
        self.stats = QLabel("")
        self.stats.setFont(QFont("Consolas", 10))
        lay.addWidget(self.stats)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        lay.addWidget(self.bar)
        stop = QPushButton(t("cancel"))
        stop.clicked.connect(self.reject)
        lay.addWidget(stop, alignment=Qt.AlignRight)
        self.hung = False
        self.t0 = time.time()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

    def _tick(self):
        v = self.view
        if not v.error and time.time() - self.t0 > 5 and (v.context() is None or not v.context().isValid()):
            v.error = tl("No se pudo crear el contexto OpenGL (controlador de la gráfica ausente o muy antiguo).",
                         "Could not create an OpenGL context (graphics driver missing or very old).")
        if v.error:
            self.timer.stop()
            self.accept()
            return
        snap = sensors.get().snapshot() if sensors.get().available else []
        gt = sensors.gpu_temp(snap)
        load = sensors.gpu_load(snap)
        el = time.time() - (v.started or time.time())
        if v.calibrated:
            self.series.append([round(el), round(gt, 1) if gt else None, round(load) if load else None])
            mp, fps = v.score()
            self.stats.setText(f"{v.renderer} · {mp:,.0f} Mpx/s · {fps:.0f} fps · x{v.layers}"
                               + (f" · {gt:.0f} °C" if gt else "") + (f" · {load:.0f} %" if load else ""))
            self.bar.setValue(int(min(el / self.duration, 1) * 1000))
        else:
            self.stats.setText(tl("Ajustando la carga...", "Calibrating load..."))
        if time.time() - v.last_paint > 8 and time.time() - self.t0 > 10:
            self.hung = True
            self.timer.stop()
            self.accept()
        if v.done:
            self.timer.stop()
            self.accept()


def test_gpu3d(parent) -> TestResult:
    r = TestResult("gpu3d")
    duration = 300 if getattr(parent, "mode", "quick") == "full" else 45
    dlg = Gpu3DDialog(parent, duration)
    dlg.resize(1000, 680)
    code = dlg.exec()
    v = dlg.view
    if v.error:
        r.problem(tl(f"No se pudo usar la aceleración 3D: {v.error[:200]}", f"3D acceleration unavailable: {v.error[:200]}"), FAIL)
        return r.finish()
    r.add(f"OpenGL: {v.renderer} · {v.vendor} · {v.version}")
    if not v.calibrated or (code != QDialog.Accepted and v.frames < 10):
        r.status = SKIP
        r.add(tl("Prueba cancelada.", "Test cancelled."))
        return r.finish()
    r.status = OK
    mp, fps = v.score()
    r.metrics.update({"mpix": round(mp), "series": dlg.series})
    r.add(tl(f"Puntuación 3D: {mp:,.0f} Mpx/s ({fps:.1f} fotogramas/s con carga x{v.layers})",
             f"3D score: {mp:,.0f} Mpx/s ({fps:.1f} frames/s at load x{v.layers})"))
    r.add(tl("Comparable entre equipos probados con este programa.", "Comparable between computers tested with this program."))
    low = v.renderer.lower()
    if any(k in low for k in ("llvmpipe", "software", "gdi generic", "basic render")):
        r.problem(tl("La gráfica funciona sin aceleración (por software): falta el controlador.",
                     "Graphics run without acceleration (software): driver missing."), FAIL)
    temps = [s[1] for s in dlg.series if s[1]]
    if temps:
        tmax = max(temps)
        r.metrics["temp_max"] = round(tmax)
        r.add(tl(f"Temperatura de la gráfica: máximo {tmax:.0f} °C", f"Graphics temperature: max {tmax:.0f} °C"))
        if tmax >= 95:
            r.problem(tl("La gráfica se calienta demasiado: revisa ventiladores y polvo.",
                         "The graphics card runs too hot: check fans and dust."), WARN)
    if v.mismatches:
        r.problem(tl(f"Fallos de imagen: el mismo fotograma salió distinto {v.mismatches} de {v.checks} veces "
                     "(memoria de vídeo o chip gráfico con problemas, o sobrecalentamiento).",
                     f"Image errors: the same frame rendered differently {v.mismatches} of {v.checks} times "
                     "(faulty video memory or GPU, or overheating)."), FAIL)
    elif v.checks:
        r.add(tl(f"Sin fallos de imagen ({v.checks} comprobaciones).", f"No image errors ({v.checks} checks)."))
    if dlg.hung:
        r.problem(tl("La gráfica dejó de responder durante la prueba.", "The graphics card stopped responding during the test."), FAIL)
    return r.finish()


def configure_default_format():
    """Sin sincronización vertical, para que la prueba no quede limitada a 60 fps. Llamar antes de QApplication."""
    fmt = QSurfaceFormat()
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)
