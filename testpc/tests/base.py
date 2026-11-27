"""Tipos comunes de las pruebas."""

from dataclasses import dataclass, field

OK, WARN, FAIL, SKIP, INFO = "ok", "warn", "fail", "skip", "info"

# Peso de cada prueba en la nota global (las más importantes pesan más)
WEIGHTS = {
    "disk_health": 3.0, "disk_speed": 1.5, "disk_surface": 2.0, "cpu": 2.0, "ram": 2.5,
    "battery": 2.0, "network": 1.0, "readers": 0.5, "security": 2.0, "gpu": 1.0, "drivers": 1.0,
    "screen": 2.5, "audio": 1.5, "mic": 1.0, "webcam": 1.0, "keyboard": 2.0, "mouse": 1.5, "usb": 1.5,
    "sensors": 2.0, "gpu3d": 2.0, "touch": 1.5, "video_out": 1.0, "headphones": 1.0, "brightness": 1.0, "power": 2.0,
    "parts": 1.0, "sleep": 1.5, "autonomy": 2.0,
}


@dataclass
class TestResult:
    test_id: str
    status: str = SKIP
    score: float | None = None          # 0-100
    details: list = field(default_factory=list)   # líneas de detalle
    problems: list = field(default_factory=list)  # problemas detectados (salen en el resumen)
    metrics: dict = field(default_factory=dict)   # valores numéricos (para comparar equipos)

    def add(self, line: str):
        self.details.append(line)

    def problem(self, line: str, status: str = WARN):
        self.problems.append(line)
        self.worsen(status)

    def worsen(self, status: str):
        order = [SKIP, INFO, OK, WARN, FAIL]
        if self.status in (SKIP, INFO) or order.index(status) > order.index(self.status):
            self.status = status

    def finish(self):
        """Pone la nota según el estado si la prueba no la ha calculado."""
        if self.status in (SKIP, INFO):
            self.score = None
        elif self.score is None:
            self.score = {OK: 100, WARN: 60, FAIL: 15}[self.status]
        return self

    def to_dict(self):
        return {"id": self.test_id, "status": self.status, "score": self.score,
                "details": self.details, "problems": self.problems, "metrics": self.metrics}


def global_score(results: list) -> float | None:
    total = weight = 0.0
    worst_fail = False
    for r in results:
        if r.score is None:
            continue
        w = WEIGHTS.get(r.test_id, 1.0)
        total += r.score * w
        weight += w
        worst_fail = worst_fail or r.status == FAIL
    if not weight:
        return None
    score = total / weight / 10  # sobre 10
    # Un fallo grave (disco, RAM, pantalla...) no puede dar nota alta
    if worst_fail:
        score = min(score, 6.0)
    return round(score, 1)
