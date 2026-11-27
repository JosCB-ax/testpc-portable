"""Ventana principal."""

import datetime as dt
import json
import os
import traceback

from PySide6.QtCore import QThread, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPalette
from PySide6.QtWidgets import (QApplication, QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton, QStyleFactory, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTextBrowser, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from . import APP_NAME, APP_VERSION, live, report, sysinfo
from .i18n import get_language, set_language, t, tl
from .platform_utils import app_dir, is_admin, reports_dir
from .tests.auto import AUTO_TESTS, Ctx
from .tests.base import FAIL, INFO, OK, SKIP, WARN, TestResult, global_score
from .tests.gpu3d import test_gpu3d
from .tests.guided import GUIDED_TESTS as _G1
from .tests.guided2 import GUIDED2_TESTS
from .tests.guided3 import GUIDED3_TESTS

GUIDED_TESTS = {"gpu3d": test_gpu3d, **_G1, **GUIDED2_TESTS, **GUIDED3_TESTS}

# Orden en el que aparecen las pruebas en la lista
TEST_ORDER = ["security", "parts", "drivers", "disk_health", "battery", "sensors", "gpu", "readers", "network", "disk_speed", "ram",
              "cpu", "gpu3d", "screen", "touch", "brightness", "video_out", "audio", "headphones", "mic", "webcam",
              "keyboard", "mouse", "usb", "power", "sleep", "autonomy", "disk_surface"]
DEFAULT_OFF = {"disk_surface", "autonomy"}  # muy larga: solo si se marca a mano

SETTINGS_FILE = os.path.join(app_dir(), "testpc_ajustes.json")


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(**kw):
    s = load_settings()
    s.update(kw)
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
            json.dump(s, fh)
    except OSError:
        pass


def apply_theme(app: QApplication, dark: bool):
    app.setStyle(QStyleFactory.create("Fusion"))
    pal = QPalette()
    if dark:
        c = {QPalette.Window: "#1f2227", QPalette.WindowText: "#e8e8e8", QPalette.Base: "#16181c",
             QPalette.AlternateBase: "#24272d", QPalette.Text: "#e8e8e8", QPalette.Button: "#2b2f36",
             QPalette.ButtonText: "#e8e8e8", QPalette.Highlight: "#3d7eff", QPalette.HighlightedText: "#ffffff",
             QPalette.ToolTipBase: "#2b2f36", QPalette.ToolTipText: "#e8e8e8", QPalette.PlaceholderText: "#8a8f98",
             QPalette.Link: "#7aa7ff"}
    else:
        c = {QPalette.Window: "#f4f5f7", QPalette.WindowText: "#1d1f23", QPalette.Base: "#ffffff",
             QPalette.AlternateBase: "#f0f1f3", QPalette.Text: "#1d1f23", QPalette.Button: "#ffffff",
             QPalette.ButtonText: "#1d1f23", QPalette.Highlight: "#2f6bff", QPalette.HighlightedText: "#ffffff",
             QPalette.ToolTipBase: "#ffffff", QPalette.ToolTipText: "#1d1f23", QPalette.PlaceholderText: "#8a8f98",
             QPalette.Link: "#2f6bff"}
    for role, color in c.items():
        pal.setColor(role, QColor(color))
    app.setPalette(pal)
    app.setStyleSheet("""
        QPushButton { padding: 7px 14px; border-radius: 6px; border: 1px solid palette(mid); }
        QPushButton#primary { background: #2f6bff; color: white; border: none; font-weight: 600; }
        QPushButton#primary:disabled { background: #7f9cd9; }
        QTabWidget::pane { border: none; }
        QTabBar::tab { padding: 8px 18px; }
        QLabel#banner { background: #ef8f00; color: black; padding: 6px 10px; border-radius: 6px; }
        QTreeWidget, QTableWidget { border: 1px solid palette(mid); border-radius: 6px; }
    """)


class InventoryWorker(QThread):
    done = Signal(dict)

    def run(self):
        try:
            data = sysinfo.collect()
        except Exception:  # noqa: BLE001
            data = {"error": traceback.format_exc()}
        self.done.emit(data)


class AutoWorker(QThread):
    progress = Signal(str, float, str)
    result = Signal(object)

    def __init__(self, data, ids, mode):
        super().__init__()
        self.data, self.ids, self.mode = data, ids, mode
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        for tid in self.ids:
            if self._cancel:
                break
            self.progress.emit(tid, 0.0, "")
            ctx = Ctx(self.data, self.mode, lambda f, txt, tid=tid: self.progress.emit(tid, f, txt), lambda: self._cancel)
            try:
                res = AUTO_TESTS[tid](ctx)
            except Exception as e:  # noqa: BLE001
                res = TestResult(tid, status=WARN)
                res.add(tl(f"Error interno de la prueba: {e}", f"Internal test error: {e}"))
                res.finish()
            self.result.emit(res)


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        s = load_settings()
        self.dark = s.get("dark", True)
        self.data = None
        self.results = {}
        self.worker = None
        self.guided_queue = []
        self.running = False
        self.setWindowTitle(f"{'TestPC Live' if live.IS_LIVE else APP_NAME} {APP_VERSION}")
        self.resize(1080, 760)
        apply_theme(app, self.dark)
        self._build()
        self.inv_worker = InventoryWorker()
        self.inv_worker.done.connect(self._inventory_ready)
        self.inv_worker.start()

    # ------------------------------------------------------------------ UI
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 12, 16, 12)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        self.title = QLabel("TestPC Live" if live.IS_LIVE else APP_NAME)
        self.title.setStyleSheet("font-size: 22px; font-weight: 700;")
        self.subtitle = QLabel()
        self.machine = QLabel()
        self.machine.setStyleSheet("font-size: 14px; font-weight: 600;")
        titles.addWidget(self.title)
        titles.addWidget(self.subtitle)
        titles.addWidget(self.machine)
        header.addLayout(titles, 1)
        self.lang_btn = QPushButton()
        self.lang_btn.clicked.connect(self._toggle_lang)
        self.dark_btn = QPushButton()
        self.dark_btn.clicked.connect(self._toggle_dark)
        header.addWidget(self.lang_btn, alignment=Qt.AlignTop)
        header.addWidget(self.dark_btn, alignment=Qt.AlignTop)
        root.addLayout(header)

        self.banner = QLabel()
        self.banner.setObjectName("banner")
        self.banner.setVisible(not is_admin())
        root.addWidget(self.banner)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        # Equipo
        self.inv_tree = QTreeWidget()
        self.inv_tree.setColumnCount(2)
        self.inv_tree.setHeaderHidden(True)
        self.inv_tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tabs.addTab(self.inv_tree, "")

        # Pruebas
        tests_w = QWidget()
        tl_ = QVBoxLayout(tests_w)
        btns = QHBoxLayout()
        self.quick_btn = QPushButton()
        self.quick_btn.setObjectName("primary")
        self.quick_btn.clicked.connect(lambda: self.start(mode="quick", preset=True))
        self.full_btn = QPushButton()
        self.full_btn.clicked.connect(lambda: self.start(mode="full", preset=True))
        self.sel_btn = QPushButton()
        self.sel_btn.clicked.connect(lambda: self.start(mode="full" if self.full_chk.isChecked() else "quick"))
        self.full_chk = QCheckBox()
        self.cancel_btn = QPushButton()
        self.cancel_btn.clicked.connect(self.cancel)
        self.cancel_btn.setEnabled(False)
        for b in (self.quick_btn, self.full_btn, self.sel_btn, self.full_chk):
            btns.addWidget(b)
        btns.addStretch()
        btns.addWidget(self.cancel_btn)
        tl_.addLayout(btns)
        self.test_table = QTableWidget(len(TEST_ORDER), 3)
        self.test_table.verticalHeader().setVisible(False)
        self.test_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.test_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.test_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.test_table.setSelectionMode(QTableWidget.NoSelection)
        self.test_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.checks, self.bars = {}, {}
        for row, tid in enumerate(TEST_ORDER):
            chk = QCheckBox()
            chk.setChecked(tid not in DEFAULT_OFF)
            self.checks[tid] = chk
            self.test_table.setCellWidget(row, 0, chk)
            self.test_table.setItem(row, 1, QTableWidgetItem(""))
            bar = QProgressBar()
            bar.setRange(0, 1000)
            bar.setValue(0)
            bar.setFormat("")
            self.bars[tid] = bar
            self.test_table.setCellWidget(row, 2, bar)
        tl_.addWidget(self.test_table, 1)
        self.status_lbl = QLabel()
        tl_.addWidget(self.status_lbl)
        self.tabs.addTab(tests_w, "")

        # Resultados
        res_w = QWidget()
        rl = QVBoxLayout(res_w)
        top = QHBoxLayout()
        score_box = QVBoxLayout()
        self.score_title = QLabel()
        self.score_lbl = QLabel("-")
        self.score_lbl.setStyleSheet("font-size: 44px; font-weight: 800;")
        self.verdict_lbl = QLabel()
        self.verdict_lbl.setStyleSheet("font-size: 15px; font-weight: 600;")
        for w in (self.score_title, self.score_lbl, self.verdict_lbl):
            score_box.addWidget(w)
        top.addLayout(score_box, 1)
        side = QVBoxLayout()
        self.pdf_btn = QPushButton()
        self.pdf_btn.setObjectName("primary")
        self.pdf_btn.clicked.connect(self.export_pdf)
        self.pdf_btn.setEnabled(False)
        self.folder_btn = QPushButton()
        self.folder_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(reports_dir())))
        side.addWidget(self.pdf_btn)
        side.addWidget(self.folder_btn)
        self.usb_btn = QPushButton()
        self.usb_btn.clicked.connect(self._copy_to_usb)
        self.off_btn = QPushButton()
        self.off_btn.clicked.connect(self._poweroff)
        for b in (self.usb_btn, self.off_btn):
            b.setVisible(live.IS_LIVE)
            side.addWidget(b)
        side.addStretch()
        top.addLayout(side)
        rl.addLayout(top)
        self.res_tree = QTreeWidget()
        self.res_tree.setColumnCount(3)
        self.res_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.res_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.res_tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.res_tree.setWordWrap(True)
        rl.addWidget(self.res_tree, 3)
        self.hist_lbl = QLabel()
        self.hist_lbl.setStyleSheet("font-weight: 600; margin-top: 6px;")
        rl.addWidget(self.hist_lbl)
        self.hist_table = QTableWidget(0, len(report.HISTORY_FIELDS) - 1)
        self.hist_table.verticalHeader().setVisible(False)
        self.hist_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.hist_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.hist_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        rl.addWidget(self.hist_table, 1)
        self.tabs.addTab(res_w, "")

        # Acerca de
        self.about = QTextBrowser()
        self.about.setOpenExternalLinks(True)
        self.tabs.addTab(self.about, "")

        self.retranslate()

    def retranslate(self):
        self.subtitle.setText(t("app_subtitle"))
        self.lang_btn.setText(t("language"))
        self.dark_btn.setText(tl("☀ Modo claro", "☀ Light mode") if self.dark else "🌙 " + t("dark_mode"))
        self.banner.setText("⚠ " + t("admin_warning"))
        for i, key in enumerate(("tab_summary", "tab_tests", "tab_results", "tab_about")):
            self.tabs.setTabText(i, t(key))
        self.quick_btn.setText(t("quick_test"))
        self.full_btn.setText(t("full_test"))
        self.sel_btn.setText(t("run_selected"))
        self.full_chk.setText(tl("Modo completo", "Full mode"))
        self.cancel_btn.setText(t("cancel"))
        self.test_table.setHorizontalHeaderLabels([tl("Prueba", "Test"), t("status"), tl("Progreso", "Progress")])
        for row, tid in enumerate(TEST_ORDER):
            self.checks[tid].setText(t("t_" + tid))
            self._set_row_status(tid, self.results[tid].status if tid in self.results else None)
        self.score_title.setText(t("global_score"))
        self.pdf_btn.setText(t("export_pdf"))
        self.folder_btn.setText(tl("Abrir carpeta de informes", "Open reports folder"))
        self.folder_btn.setVisible(not live.IS_LIVE)
        self.usb_btn.setText(tl("Copiar informes a un pendrive", "Copy reports to a USB stick"))
        self.off_btn.setText(tl("Apagar el equipo", "Shut down"))
        self.res_tree.setHeaderLabels([t("component"), t("status"), t("score")])
        self.hist_lbl.setText(tl("Equipos probados anteriormente (para comparar)", "Previously tested computers (to compare)"))
        self.hist_table.setHorizontalHeaderLabels([tl("Fecha", "Date"), tl("Equipo", "Computer"), t("score"),
                                                   tl("CPU 1 núcleo", "CPU single"), tl("CPU multi", "CPU multi"),
                                                   tl("Gráfica 3D", "3D graphics"), tl("Disco MB/s", "Disk MB/s"),
                                                   tl("Batería %", "Battery %"), tl("CPU °C máx.", "CPU max °C")])
        self.about.setHtml(t("about_text", app=APP_NAME, ver=APP_VERSION, year=dt.date.today().year, ai=t("ai_notice")))
        if self.data is None:
            self.machine.setText(t("loading_inventory"))
        else:
            self._fill_inventory()
        self._fill_results()
        self._fill_history()

    def _toggle_lang(self):
        set_language("en" if get_language() == "es" else "es")
        save_settings(lang=get_language())
        self.retranslate()

    def _toggle_dark(self):
        self.dark = not self.dark
        save_settings(dark=self.dark)
        apply_theme(self.app, self.dark)
        self.retranslate()

    # ------------------------------------------------------------ inventario
    def _inventory_ready(self, data):
        self.data = data
        if data.get("error"):
            QMessageBox.warning(self, APP_NAME, data["error"][:2000])
        self._fill_inventory()

    def _fill_inventory(self):
        self.machine.setText(sysinfo.summary_line(self.data))
        self.inv_tree.clear()
        bold = QFont()
        bold.setBold(True)
        for title, rows in sysinfo.build_sections(self.data):
            top = QTreeWidgetItem([title, ""])
            top.setFont(0, bold)
            self.inv_tree.addTopLevelItem(top)
            for k, v in rows:
                QTreeWidgetItem(top, [k, str(v)])
            top.setExpanded(True)

    # ----------------------------------------------------------------- pruebas
    def _set_row_status(self, tid, status, text=None):
        row = TEST_ORDER.index(tid)
        item = self.test_table.item(row, 1)
        if status is None:
            item.setText(text or "")
            item.setForeground(self.palette().color(QPalette.Text))
            return
        item.setText(text or t("st_" + status))
        item.setForeground(QColor(report.STATUS_COLORS.get(status, "#888")))

    def start(self, mode="quick", preset=False):
        if self.data is None:
            QMessageBox.information(self, APP_NAME, t("loading_inventory"))
            return
        if self.running:
            return
        if preset:
            for tid, chk in self.checks.items():
                chk.setChecked(tid not in DEFAULT_OFF)
        ids = [tid for tid in TEST_ORDER if self.checks[tid].isChecked()]
        if not ids:
            return
        self.mode = mode
        self.running = True
        self._history_saved = False
        for b in (self.quick_btn, self.full_btn, self.sel_btn):
            b.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        for tid in ids:
            self.results.pop(tid, None)
            self.bars[tid].setValue(0)
            self.bars[tid].setFormat("")
            self._set_row_status(tid, None, t("pending"))
        auto_ids = [tid for tid in ids if tid in AUTO_TESTS]
        # La CPU y el escaneo de superficie van al final para no molestar a las pruebas guiadas
        auto_ids.sort(key=lambda x: {"cpu": 1, "disk_surface": 2}.get(x, 0))
        self.guided_queue = [tid for tid in ids if tid in GUIDED_TESTS]
        self.auto_pending = set(auto_ids)
        if auto_ids:
            self.worker = AutoWorker(self.data, auto_ids, mode)
            self.worker.progress.connect(self._auto_progress)
            self.worker.result.connect(self._add_result)
            self.worker.finished.connect(self._auto_finished)
            self.worker.start()
        else:
            self.worker = None
        if self.guided_queue:
            QMessageBox.information(self, APP_NAME, tl(
                "Mientras las pruebas automáticas siguen en segundo plano, vamos con las pruebas guiadas. "
                "Contesta a cada pregunta con Sí o No.",
                "While the automatic tests continue in the background, let's do the guided tests. "
                "Answer each question with Yes or No."))
            QTimer.singleShot(100, self._next_guided)
        self._check_done()

    def _auto_progress(self, tid, frac, text):
        self._set_row_status(tid, None, t("running"))
        self.bars[tid].setValue(int(frac * 1000))
        self.bars[tid].setFormat(text or f"{frac:.0%}")
        self.status_lbl.setText(f'{t("t_" + tid)}: {text}')

    def _next_guided(self):
        if not self.guided_queue or not self.running:
            self.guided_queue = []
            self._check_done()
            return
        tid = self.guided_queue.pop(0)
        self._set_row_status(tid, None, t("running"))
        try:
            res = GUIDED_TESTS[tid](self)
        except Exception as e:  # noqa: BLE001
            res = TestResult(tid, status=WARN)
            res.add(tl(f"Error interno de la prueba: {e}", f"Internal test error: {e}"))
            res.finish()
        self._add_result(res)
        QTimer.singleShot(100, self._next_guided)

    def _add_result(self, res):
        self.results[res.test_id] = res
        self.auto_pending.discard(res.test_id)
        self._set_row_status(res.test_id, res.status)
        self.bars[res.test_id].setValue(1000)
        self.bars[res.test_id].setFormat(f"{res.score / 10:.1f}/10" if res.score is not None else "-")
        self._fill_results()

    def _auto_finished(self):
        self.worker = None
        self._check_done()

    def _check_done(self):
        if self.worker is None and not self.guided_queue and self.running:
            self.running = False
            for b in (self.quick_btn, self.full_btn, self.sel_btn):
                b.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.status_lbl.setText(t("done"))
            self.tabs.setCurrentIndex(2)
            if self.results:
                try:
                    path = self.export_pdf(silent=True)
                    self.status_lbl.setText(t("report_saved", path=path).replace("\n", " "))
                except Exception as e:  # noqa: BLE001
                    self.status_lbl.setText(str(e))

    def cancel(self):
        self.guided_queue = []
        if self.worker:
            self.worker.cancel()
        self.status_lbl.setText(tl("Cancelando...", "Cancelling..."))

    # -------------------------------------------------------------- resultados
    def ordered_results(self):
        return [self.results[tid] for tid in TEST_ORDER if tid in self.results]

    def _fill_results(self):
        results = self.ordered_results()
        self.res_tree.clear()
        self.pdf_btn.setEnabled(bool(results))
        if not results:
            self.score_lbl.setText("-")
            self.verdict_lbl.setText(t("no_results"))
            return
        score = global_score(results)
        self.score_lbl.setText(f"{score:.1f}/10" if score is not None else "-")
        self.score_lbl.setStyleSheet(f"font-size: 44px; font-weight: 800; color: {report.score_color(score)};")
        self.verdict_lbl.setText(report.verdict(score))
        for r in results:
            col = QColor(report.STATUS_COLORS[r.status])
            top = QTreeWidgetItem([t("t_" + r.test_id), "● " + report.status_label(r.status),
                                   f"{r.score / 10:.1f}" if r.score is not None else "-"])
            top.setForeground(1, col)
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            for p in r.problems:
                it = QTreeWidgetItem(top, ["⚠ " + p])
                it.setForeground(0, col)
            for d in r.details:
                QTreeWidgetItem(top, [d])
            self.res_tree.addTopLevelItem(top)
            top.setExpanded(r.status in (WARN, FAIL))
            top.setFirstColumnSpanned(False)

    def _fill_history(self):
        rows = report.read_history()[-50:][::-1]
        self.hist_table.setRowCount(len(rows))
        keys = report.HISTORY_FIELDS[:-1]
        for i, row in enumerate(rows):
            for j, k in enumerate(keys):
                self.hist_table.setItem(i, j, QTableWidgetItem(str(row.get(k, ""))))

    def export_pdf(self, silent=False):
        results = self.ordered_results()
        if not results:
            return None
        # El historial se guarda una sola vez por cada tanda de pruebas
        first = not getattr(self, "_history_saved", False)
        path = report.save_pdf(self.data, results, history=first)
        self._history_saved = True
        self._fill_history()
        if not silent:
            QMessageBox.information(self, APP_NAME, t("report_saved", path=path))
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        return path

    def _copy_to_usb(self):
        from PySide6.QtWidgets import QInputDialog

        targets = live.usb_targets()
        if not targets:
            QMessageBox.information(self, APP_NAME, tl("Conecta un pendrive (FAT32, exFAT o NTFS) y vuelve a pulsar.",
                                                       "Plug in a USB stick (FAT32, exFAT or NTFS) and press again."))
            return
        labels = [lab for _, lab in targets]
        choice, ok = QInputDialog.getItem(self, APP_NAME, tl("¿En qué pendrive guardo los informes?", "Which USB stick?"), labels, 0, False)
        if not ok:
            return
        dev = targets[labels.index(choice)][0]
        try:
            if not self.ordered_results() or not os.listdir(reports_dir()):
                self.export_pdf(silent=True)
            where = live.copy_reports(dev)
            QMessageBox.information(self, APP_NAME, tl(f"Informes copiados en {where}. Ya puedes quitar el pendrive.",
                                                       f"Reports copied to {where}. You can unplug the stick."))
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, APP_NAME, str(e))

    def _poweroff(self):
        if QMessageBox.question(self, APP_NAME, tl("¿Apagar el equipo?", "Shut down the computer?")) == QMessageBox.Yes:
            live.poweroff()

    def closeEvent(self, e):
        if self.worker:
            self.worker.cancel()
            self.worker.wait(5000)
        super().closeEvent(e)
