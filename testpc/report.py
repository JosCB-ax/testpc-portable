"""Informe PDF y historial de equipos probados."""

import csv
import hashlib
import datetime as dt
import json
import os
import re

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import APP_NAME, APP_VERSION, sysinfo
from .i18n import t, tl
from .platform_utils import reports_dir
from .tests.base import FAIL, INFO, OK, SKIP, WARN, global_score

STATUS_COLORS = {OK: "#2e7d32", WARN: "#ef8f00", FAIL: "#c62828", SKIP: "#8a8a8a", INFO: "#1565c0"}

_FONT, _FONT_BOLD = "Helvetica", "Helvetica-Bold"


def _register_fonts():
    global _FONT, _FONT_BOLD
    candidates = [
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    for reg, bold in candidates:
        if os.path.isfile(reg) and os.path.isfile(bold):
            try:
                pdfmetrics.registerFont(TTFont("TPC", reg))
                pdfmetrics.registerFont(TTFont("TPC-Bold", bold))
                _FONT, _FONT_BOLD = "TPC", "TPC-Bold"
                return
            except Exception:
                continue


def _esc(text) -> str:
    s = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if _FONT == "Helvetica":  # la fuente básica solo tiene caracteres latinos
        s = s.replace("→", "->").replace("✔", "OK").replace("✘", "X").replace("⚠", "!")
        s = s.encode("latin-1", "replace").decode("latin-1")
    return s


def status_label(status: str) -> str:
    return t(f"st_{status}")


def verdict(score) -> str:
    if score is None:
        return ""
    return t("verdict_good") if score >= 8 else (t("verdict_fair") if score >= 6 else t("verdict_bad"))


def score_color(score) -> str:
    if score is None:
        return "#8a8a8a"
    return STATUS_COLORS[OK] if score >= 8 else (STATUS_COLORS[WARN] if score >= 6 else STATUS_COLORS[FAIL])


def _safe_name(text: str) -> str:
    return re.sub(r"[^\w\-]+", "_", text).strip("_")[:50] or "PC"


def save_pdf(data: dict, results: list, path: str | None = None, history: bool = True) -> str:
    _register_fonts()
    now = dt.datetime.now()
    model = sysinfo.summary_line(data)
    if not path:
        path = os.path.join(reports_dir(), f"TestPC_{_safe_name(model)}_{now:%Y%m%d_%H%M}.pdf")
    score = global_score(results)

    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName=_FONT, fontSize=9, leading=12)
    small = ParagraphStyle("s", parent=base, fontSize=8, leading=10, textColor=colors.HexColor("#555555"))
    h1 = ParagraphStyle("h1", parent=base, fontName=_FONT_BOLD, fontSize=20, leading=24)
    h2 = ParagraphStyle("h2", parent=base, fontName=_FONT_BOLD, fontSize=13, leading=16, spaceBefore=10, spaceAfter=4)
    big = ParagraphStyle("big", parent=base, fontName=_FONT_BOLD, fontSize=34, leading=38, alignment=TA_CENTER,
                         textColor=colors.HexColor(score_color(score)))
    center = ParagraphStyle("c", parent=base, alignment=TA_CENTER, fontName=_FONT_BOLD, fontSize=11)

    story = [Paragraph(_esc(t("report_title")), h1),
             Paragraph(_esc(model), ParagraphStyle("m", parent=base, fontSize=12, leading=15)),
             Paragraph(_esc(t("generated", date=now.strftime("%d/%m/%Y %H:%M"), app=APP_NAME, ver=APP_VERSION)), small),
             Spacer(1, 6 * mm)]

    # Nota global
    score_txt = f"{score:.1f}/10" if score is not None else "-"
    box = Table([[Paragraph(_esc(t("global_score")), center)], [Paragraph(score_txt, big)],
                 [Paragraph(_esc(verdict(score)), center)]], colWidths=[80 * mm])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor(score_color(score))),
                             ("ROUNDEDCORNERS", [6, 6, 6, 6]), ("TOPPADDING", (0, 0), (-1, -1), 6),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    code, qr_text = verification(data, results, score, now)
    qr = QrCodeWidget(qr_text)
    b = qr.getBounds()
    size = 34 * mm
    dqr = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    dqr.add(qr)
    qr_cell = [dqr, Paragraph(_esc(tl("Código de verificación", "Verification code")) + f"<br/><b>{code}</b>", small)]
    top = Table([[box, qr_cell]], colWidths=[100 * mm, 70 * mm])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "CENTER")]))
    story += [top, Paragraph(_esc(tl("Escanea el QR con el móvil: sus datos (equipo, nº de serie, fecha, nota y código) deben coincidir "
                                     "con este informe. Si no coinciden, el informe se ha modificado.",
                                     "Scan the QR with a phone: its data (computer, serial, date, score and code) must match this "
                                     "report. If they don't, the report has been modified.")), small), Spacer(1, 5 * mm)]

    # Tabla resumen por componente
    rows = [[Paragraph(_esc(t("component")), base), Paragraph(_esc(t("status")), base), Paragraph(_esc(t("score")), base)]]
    style = [("FONTNAME", (0, 0), (-1, 0), _FONT_BOLD), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
             ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for i, r in enumerate(results, start=1):
        col = colors.HexColor(STATUS_COLORS[r.status])
        rows.append([Paragraph(_esc(t("t_" + r.test_id)), base),
                     Paragraph(f'<font color="{STATUS_COLORS[r.status]}">● </font>{_esc(status_label(r.status))}', base),
                     Paragraph(f"{r.score / 10:.1f}" if r.score is not None else "-", base)])
        style.append(("LINEBEFORE", (0, i), (0, i), 3, col))
    tbl = Table(rows, colWidths=[95 * mm, 45 * mm, 25 * mm])
    tbl.setStyle(TableStyle(style))
    story += [tbl]

    # Problemas
    story.append(Paragraph(_esc(t("problems")), h2))
    probs = [(r, p) for r in results for p in r.problems]
    if not probs:
        story.append(Paragraph(_esc(t("no_problems")), base))
    for r, p in probs:
        story.append(Paragraph(f'<font color="{STATUS_COLORS[r.status]}">●</font> <b>{_esc(t("t_" + r.test_id))}:</b> {_esc(p)}', base))

    # Detalles de cada prueba
    story.append(Paragraph(_esc(tl("Detalles de las pruebas", "Test details")), h2))
    for r in results:
        block = [Paragraph(f'<b>{_esc(t("t_" + r.test_id))}</b> · <font color="{STATUS_COLORS[r.status]}">{_esc(status_label(r.status))}</font>', base)]
        block += [Paragraph("&nbsp;&nbsp;" + _esc(d), small) for d in r.details]
        chart = _chart(r)
        if chart:
            block.append(chart)
        block.append(Spacer(1, 2 * mm))
        story.append(KeepTogether(block))

    # Inventario
    story.append(Paragraph(_esc(t("inventory")), h2))
    for title, items in sysinfo.build_sections(data):
        trows = [[Paragraph(f"<b>{_esc(title)}</b>", base), ""]]
        trows += [[Paragraph(_esc(k), small), Paragraph(_esc(v), small)] for k, v in items]
        it = Table(trows, colWidths=[50 * mm, 120 * mm])
        it.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
                                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd")),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [it, Spacer(1, 3 * mm)]

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(_esc(tl("Este informe refleja el estado del equipo en el momento de la prueba y no sustituye a una revisión técnica profesional.",
                                   "This report reflects the computer's condition at the time of testing and does not replace a professional inspection.")), small))
    story.append(Paragraph(_esc(f"© {now.year} JosCB · {t('ai_notice')}"), small))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(_FONT, 7)
        canvas.setFillColor(colors.HexColor("#888888"))
        canvas.drawString(15 * mm, 10 * mm, f"{APP_NAME} {APP_VERSION} · {model}")
        canvas.drawRightString(195 * mm, 10 * mm, str(doc.page))
        canvas.restoreState()

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
                            bottomMargin=18 * mm, title=t("report_title"), author="JosCB")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)

    # Copia en JSON para poder compararlo o reabrirlo después
    with open(path[:-4] + ".json", "w", encoding="utf-8") as fh:
        json.dump({"date": now.isoformat(), "model": model, "score": score,
                   "results": [r.to_dict() for r in results]}, fh, ensure_ascii=False, indent=1)
    if history:
        append_history(model, score, results)
    return path


HISTORY_FIELDS = ["fecha", "equipo", "nota", "cpu_1_nucleo", "cpu_multi", "grafica_3d_Mpxs", "disco_lectura_MBs",
                  "bateria_pct", "cpu_temp_max", "problemas"]


def verification(data, results, score, now):
    """Código de verificación (SHA-256 de los datos principales) y texto del QR."""
    w = data.get("win") or {}
    serial = ((w.get("bios") or {}).get("SerialNumber") or (data.get("linux") or {}).get("product_serial") or "-").strip()
    summary = {"app": APP_VERSION, "model": sysinfo.summary_line(data), "serial": serial, "date": now.strftime("%Y-%m-%d %H:%M"),
               "score": score, "tests": {r.test_id: [r.status, r.score] for r in results}}
    digest = hashlib.sha256(json.dumps(summary, sort_keys=True, ensure_ascii=False).encode()).hexdigest().upper()
    code = "-".join(digest[i:i + 4] for i in range(0, 16, 4))
    n_prob = sum(len(r.problems) for r in results)
    text = (f"{APP_NAME} {APP_VERSION}\n{summary['model']}\nS/N: {serial}\n{summary['date']}\n"
            f"{t('global_score')}: {score}/10\n{t('problems')}: {n_prob}\n{tl('Código', 'Code')}: {code}")
    return code, text


def _chart(r):
    """Gráfica de temperatura durante el estrés (CPU) o la prueba 3D (gráfica)."""
    series = r.metrics.get("series") or []
    pts = [(p[0], p[1]) for p in series if p[1] is not None]
    if len(pts) < 3:
        return None
    d = Drawing(170 * mm, 45 * mm)
    lp = LinePlot()
    lp.x, lp.y = 12 * mm, 8 * mm
    lp.width, lp.height = 150 * mm, 32 * mm
    lp.data = [pts]
    lp.lines[0].strokeColor = colors.HexColor("#e53935")
    lp.lines[0].strokeWidth = 1.5
    lp.xValueAxis.valueMin = 0
    lp.yValueAxis.valueMin = max(0, min(p[1] for p in pts) - 10)
    lp.yValueAxis.valueMax = max(p[1] for p in pts) + 5
    for ax in (lp.xValueAxis, lp.yValueAxis):
        ax.labels.fontName = _FONT
        ax.labels.fontSize = 7
    d.add(lp)
    d.add(String(12 * mm, 41 * mm, tl("Temperatura (°C) / segundos", "Temperature (°C) / seconds"), fontName=_FONT, fontSize=7,
                 fillColor=colors.HexColor("#555555")))
    return d


def append_history(model, score, results):
    path = os.path.join(reports_dir(), "historial.csv")
    m = {r.test_id: r.metrics for r in results}
    disk_read = max([v for k, v in m.get("disk_speed", {}).items() if k.startswith("read_")] or [""], key=lambda x: x or 0)
    row = {"fecha": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "equipo": model, "nota": score,
           "cpu_1_nucleo": m.get("cpu", {}).get("single", ""), "cpu_multi": m.get("cpu", {}).get("multi", ""),
           "disco_lectura_MBs": disk_read, "bateria_pct": m.get("battery", {}).get("health", ""),
           "grafica_3d_Mpxs": m.get("gpu3d", {}).get("mpix", ""), "cpu_temp_max": m.get("cpu", {}).get("temp_max", ""),
           "problemas": sum(len(r.problems) for r in results)}
    new = not os.path.isfile(path)
    if not new:
        # Si el historial es de una versión anterior (otras columnas), se guarda aparte y se empieza uno nuevo
        try:
            with open(path, encoding="utf-8-sig") as fh:
                header = fh.readline().strip().split(";")
            if header != HISTORY_FIELDS:
                os.replace(path, path.replace(".csv", f"_anterior_{dt.datetime.now():%Y%m%d%H%M%S}.csv"))
                new = True
        except OSError:
            pass
    try:
        with open(path, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=HISTORY_FIELDS, delimiter=";")
            if new:
                w.writeheader()
            w.writerow(row)
    except OSError:
        pass


def read_history() -> list:
    path = os.path.join(reports_dir(), "historial.csv")
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh, delimiter=";"))
    except OSError:
        return []
