"""Punto de entrada de TestPC Portable."""

import multiprocessing
import sys


def main():
    multiprocessing.freeze_support()  # necesario para la prueba de CPU en el .exe
    if "--selftest" in sys.argv:
        return selftest()
    from PySide6.QtWidgets import QApplication

    from testpc import APP_NAME
    from testpc.i18n import detect_language, set_language
    from testpc.ui import MainWindow, load_settings

    from testpc.tests.gpu3d import configure_default_format

    configure_default_format()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    set_language(load_settings().get("lang") or detect_language())
    win = MainWindow(app)
    from testpc import live

    if live.IS_LIVE:
        win.showMaximized()
    else:
        win.show()
    sys.exit(app.exec())


def selftest():
    """Modo sin ventana para comprobar el programa: pruebas automáticas rápidas e informe PDF."""
    from testpc import report, sysinfo
    from testpc import ui  # noqa: F401  (comprueba que la interfaz se puede importar en el .exe)
    from testpc.i18n import set_language
    from testpc.tests.auto import AUTO_TESTS, Ctx

    set_language("es")
    data = sysinfo.collect()
    results = []
    for tid, fn in AUTO_TESTS.items():
        if tid == "disk_surface":
            continue
        res = fn(Ctx(data, "quick"))
        results.append(res)
        print(f"{tid}: {res.status} {res.score}", flush=True)
    print(report.save_pdf(data, results), flush=True)


if __name__ == "__main__":
    main()
