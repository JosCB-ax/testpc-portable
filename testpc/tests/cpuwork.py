"""Trabajo de CPU que se ejecuta en procesos aparte (no importa Qt para arrancar rápido)."""

import time

_BLOCK = 20000


def _block() -> int:
    acc = 0
    for i in range(_BLOCK):
        acc = (acc * 31 + i * i) % 1000003
    return acc


EXPECTED = _block()


def work(seconds: float):
    """Repite un bloque fijo durante 'seconds'. Devuelve (bloques, errores de cálculo)."""
    end = time.perf_counter() + seconds
    blocks = errors = 0
    while time.perf_counter() < end:
        if _block() != EXPECTED:
            errors += 1
        blocks += 1
    return blocks, errors
