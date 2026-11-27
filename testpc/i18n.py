"""Textos en español e inglés. Uso: t("clave") o t("clave", n=3)."""

import locale

_lang = "es"

STRINGS = {
    # --- General ---
    "app_subtitle": {"es": "Diagnóstico completo del PC, sin instalar nada",
                     "en": "Full PC diagnostics, nothing to install"},
    "tab_summary": {"es": "Equipo", "en": "Computer"},
    "tab_tests": {"es": "Pruebas", "en": "Tests"},
    "tab_results": {"es": "Resultados", "en": "Results"},
    "tab_about": {"es": "Acerca de", "en": "About"},
    "quick_test": {"es": "Test rápido (~5 min)", "en": "Quick test (~5 min)"},
    "full_test": {"es": "Test completo (30-60 min)", "en": "Full test (30-60 min)"},
    "run_selected": {"es": "Ejecutar seleccionadas", "en": "Run selected"},
    "export_pdf": {"es": "Guardar informe PDF", "en": "Save PDF report"},
    "dark_mode": {"es": "Modo oscuro", "en": "Dark mode"},
    "language": {"es": "English", "en": "Español"},
    "loading_inventory": {"es": "Leyendo el hardware del equipo...", "en": "Reading the computer hardware..."},
    "admin_warning": {"es": "Sin permisos de administrador: algunas pruebas darán menos datos.",
                      "en": "No administrator rights: some tests will show less data."},
    "running": {"es": "En curso", "en": "Running"},
    "pending": {"es": "Pendiente", "en": "Pending"},
    "done": {"es": "Terminado", "en": "Finished"},
    "cancel": {"es": "Cancelar", "en": "Cancel"},
    "yes": {"es": "Sí", "en": "Yes"},
    "no": {"es": "No", "en": "No"},
    "next": {"es": "Siguiente", "en": "Next"},
    "finish": {"es": "Terminar", "en": "Finish"},
    "skip": {"es": "Saltar", "en": "Skip"},
    "global_score": {"es": "Nota global", "en": "Overall score"},
    "no_results": {"es": "Aún no hay resultados. Ve a la pestaña Pruebas.",
                   "en": "No results yet. Go to the Tests tab."},
    "report_saved": {"es": "Informe guardado en:\n{path}", "en": "Report saved to:\n{path}"},
    "component": {"es": "Componente", "en": "Component"},
    "status": {"es": "Estado", "en": "Status"},
    "score": {"es": "Nota", "en": "Score"},
    "details": {"es": "Detalles", "en": "Details"},
    "st_ok": {"es": "Correcto", "en": "OK"},
    "st_warn": {"es": "Revisar", "en": "Check"},
    "st_fail": {"es": "Fallo", "en": "Failed"},
    "st_skip": {"es": "No probado", "en": "Not tested"},
    "st_info": {"es": "Información", "en": "Info"},
    "verdict_good": {"es": "Equipo en buen estado", "en": "Computer in good condition"},
    "verdict_fair": {"es": "Equipo aceptable, revisa los avisos", "en": "Acceptable, check the warnings"},
    "verdict_bad": {"es": "Equipo con fallos importantes", "en": "Computer with major faults"},
    "problems": {"es": "Problemas encontrados", "en": "Problems found"},
    "no_problems": {"es": "No se han encontrado problemas.", "en": "No problems found."},
    "inventory": {"es": "Inventario del equipo", "en": "Computer inventory"},
    "report_title": {"es": "Informe de diagnóstico", "en": "Diagnostic report"},
    "generated": {"es": "Generado el {date} con {app} {ver}", "en": "Generated on {date} with {app} {ver}"},
    "ai_notice": {"es": "Programa desarrollado con ayuda de inteligencia artificial (Claude).",
                  "en": "Software developed with the help of artificial intelligence (Claude)."},
    "about_text": {
        "es": ("<h2>{app} {ver}</h2><p>© {year} JosCB. Uso gratuito; prohibida su venta.</p>"
               "<p>Programa portable: no se instala, no modifica el equipo probado y no envía datos. "
               "Solo usa Internet si ejecutas la prueba de velocidad de red.</p>"
               "<p>Los informes se guardan en la carpeta <b>Informes</b>, junto al programa.</p>"
               "<p><i>{ai}</i></p>"),
        "en": ("<h2>{app} {ver}</h2><p>© {year} JosCB. Free to use; may not be sold.</p>"
               "<p>Portable program: nothing is installed, the tested computer is not modified and no data is sent. "
               "It only uses the Internet if you run the network speed test.</p>"
               "<p>Reports are saved in the <b>Reports</b> folder, next to the program.</p>"
               "<p><i>{ai}</i></p>"),
    },

    # --- Inventario ---
    "inv_system": {"es": "Equipo", "en": "System"},
    "inv_manufacturer": {"es": "Fabricante", "en": "Manufacturer"},
    "inv_model": {"es": "Modelo", "en": "Model"},
    "inv_serial": {"es": "Número de serie", "en": "Serial number"},
    "inv_type": {"es": "Tipo", "en": "Type"},
    "inv_laptop": {"es": "Portátil", "en": "Laptop"},
    "inv_desktop": {"es": "Sobremesa", "en": "Desktop"},
    "inv_os": {"es": "Sistema operativo", "en": "Operating system"},
    "inv_license": {"es": "Licencia de Windows", "en": "Windows license"},
    "inv_bios": {"es": "BIOS / UEFI", "en": "BIOS / UEFI"},
    "inv_cpu": {"es": "Procesador", "en": "Processor"},
    "inv_cores": {"es": "Núcleos / hilos", "en": "Cores / threads"},
    "inv_ram": {"es": "Memoria RAM", "en": "Memory (RAM)"},
    "inv_gpu": {"es": "Tarjeta gráfica", "en": "Graphics card"},
    "inv_display": {"es": "Pantallas", "en": "Displays"},
    "inv_disks": {"es": "Discos", "en": "Disks"},
    "inv_battery": {"es": "Batería", "en": "Battery"},
    "inv_network": {"es": "Red", "en": "Network"},
    "inv_audio": {"es": "Audio", "en": "Audio"},
    "inv_cameras": {"es": "Cámaras", "en": "Cameras"},
    "inv_readers": {"es": "Lectores", "en": "Readers"},
    "inv_usb": {"es": "Controladoras USB", "en": "USB controllers"},
    "inv_bluetooth": {"es": "Bluetooth", "en": "Bluetooth"},
    "inv_security": {"es": "Seguridad y bloqueos", "en": "Security and locks"},
    "inv_none": {"es": "No detectado", "en": "Not detected"},
    "inv_unknown": {"es": "Desconocido", "en": "Unknown"},

    # --- Nombres de pruebas ---
    "t_disk_health": {"es": "Salud de los discos (SMART)", "en": "Disk health (SMART)"},
    "t_disk_speed": {"es": "Velocidad de los discos", "en": "Disk speed"},
    "t_disk_surface": {"es": "Escaneo de superficie del disco", "en": "Disk surface scan"},
    "t_cpu": {"es": "Procesador: rendimiento y estrés", "en": "Processor: performance and stress"},
    "t_ram": {"es": "Memoria RAM", "en": "Memory (RAM)"},
    "t_battery": {"es": "Batería", "en": "Battery"},
    "t_network": {"es": "Red, wifi y Bluetooth", "en": "Network, Wi-Fi and Bluetooth"},
    "t_readers": {"es": "Lectores (SD, DVD, tarjetas, huella)", "en": "Readers (SD, DVD, cards, fingerprint)"},
    "t_security": {"es": "Licencia, BIOS y bloqueos", "en": "License, BIOS and locks"},
    "t_sensors": {"es": "Temperaturas, ventiladores y voltajes", "en": "Temperatures, fans and voltages"},
    "t_gpu3d": {"es": "Gráfica: prueba 3D", "en": "Graphics: 3D test"},
    "t_touch": {"es": "Pantalla táctil y lápiz (guiada)", "en": "Touchscreen and pen (guided)"},
    "t_video_out": {"es": "Salidas de vídeo HDMI/DP/USB-C (guiada)", "en": "Video outputs HDMI/DP/USB-C (guided)"},
    "t_headphones": {"es": "Toma de auriculares (guiada)", "en": "Headphone jack (guided)"},
    "t_brightness": {"es": "Brillo y teclas de brillo (guiada)", "en": "Brightness and brightness keys (guided)"},
    "t_power": {"es": "Cargador y consumo de batería (guiada)", "en": "Charger and battery drain (guided)"},
    "t_parts": {"es": "Piezas cambiadas o no originales", "en": "Replaced or non-original parts"},
    "t_sleep": {"es": "Suspensión y reanudación (guiada)", "en": "Sleep and resume (guided)"},
    "t_autonomy": {"es": "Autonomía real de la batería (larga)", "en": "Real battery runtime (long)"},
    "t_drivers": {"es": "Controladores y dispositivos con error", "en": "Drivers and faulty devices"},
    "t_gpu": {"es": "Tarjeta gráfica", "en": "Graphics card"},
    "t_screen": {"es": "Pantalla (guiada)", "en": "Screen (guided)"},
    "t_audio": {"es": "Altavoces (guiada)", "en": "Speakers (guided)"},
    "t_mic": {"es": "Micrófono (guiada)", "en": "Microphone (guided)"},
    "t_webcam": {"es": "Webcam (guiada)", "en": "Webcam (guided)"},
    "t_keyboard": {"es": "Teclado (guiada)", "en": "Keyboard (guided)"},
    "t_mouse": {"es": "Ratón / touchpad (guiada)", "en": "Mouse / touchpad (guided)"},
    "t_usb": {"es": "Puertos USB (guiada, con pendrive)", "en": "USB ports (guided, with a USB stick)"},

    # --- Pantalla ---
    "screen_intro": {"es": ("Se mostrarán colores a pantalla completa. Fíjate en puntos que no cambian de color "
                            "(píxeles muertos), manchas o zonas más claras en el negro.\n\n"
                            "Haz clic o pulsa Espacio para pasar al siguiente color. Esc para salir."),
                     "en": ("Full-screen colours will be shown. Look for dots that don't change colour "
                            "(dead pixels), stains or brighter areas on black.\n\n"
                            "Click or press Space for the next colour. Esc to exit.")},
    "screen_q_pixels": {"es": "¿Has visto algún píxel muerto o atascado (un punto de color fijo)?",
                        "en": "Did you see any dead or stuck pixel (a fixed coloured dot)?"},
    "screen_q_bleed": {"es": "¿Has visto manchas, zonas claras en el negro o franjas?",
                       "en": "Did you see stains, bright areas on black or lines?"},
    "screen_q_gradient": {"es": "¿Los degradados se veían suaves, sin saltos bruscos de color?",
                          "en": "Did the gradients look smooth, without colour banding?"},

    # --- Audio ---
    "audio_intro": {"es": "Sube el volumen a un nivel medio. Vas a oír varios sonidos de prueba.",
                    "en": "Set the volume to a medium level. You will hear several test sounds."},
    "audio_left": {"es": "¿Has oído el pitido SOLO por el altavoz IZQUIERDO?",
                   "en": "Did you hear the beep ONLY from the LEFT speaker?"},
    "audio_right": {"es": "¿Has oído el pitido SOLO por el altavoz DERECHO?",
                    "en": "Did you hear the beep ONLY from the RIGHT speaker?"},
    "audio_sweep": {"es": "Barrido de graves a agudos. ¿Se oyó limpio, sin vibraciones ni ruidos raros?",
                    "en": "Sweep from low to high. Did it sound clean, without rattles or noise?"},
    "audio_replay": {"es": "Repetir sonido", "en": "Replay sound"},
    "audio_no_output": {"es": "No se ha encontrado ninguna salida de audio.", "en": "No audio output found."},

    # --- Micrófono ---
    "mic_intro": {"es": "Pulsa Grabar y habla durante 4 segundos. Después se reproducirá la grabación.",
                  "en": "Press Record and speak for 4 seconds. The recording will then be played back."},
    "mic_record": {"es": "Grabar", "en": "Record"},
    "mic_recording": {"es": "Grabando... habla ahora", "en": "Recording... speak now"},
    "mic_playing": {"es": "Reproduciendo la grabación...", "en": "Playing the recording..."},
    "mic_q": {"es": "¿Te has oído con claridad en la grabación?", "en": "Did you hear yourself clearly in the recording?"},
    "mic_none": {"es": "No se ha encontrado ningún micrófono.", "en": "No microphone found."},
    "mic_device": {"es": "Micrófono:", "en": "Microphone:"},

    # --- Webcam ---
    "cam_intro": {"es": "Comprueba que la imagen se ve bien, con buen enfoque y colores normales.",
                  "en": "Check that the image looks good, in focus and with normal colours."},
    "cam_q": {"es": "¿La imagen de esta cámara se ve correctamente?", "en": "Does this camera's image look correct?"},
    "cam_none": {"es": "No se ha encontrado ninguna cámara.", "en": "No camera found."},
    "cam_resolution": {"es": "Resolución máxima: {res}", "en": "Maximum resolution: {res}"},
    "cam_waiting": {"es": "Abriendo la cámara...", "en": "Opening the camera..."},

    # --- Teclado ---
    "kb_intro": {"es": ("Pulsa todas las teclas, una por una. Cada tecla que funcione se pondrá verde. "
                        "Algunas teclas especiales (Fn, Windows) pueden no detectarse; no es un fallo."),
                 "en": ("Press every key, one by one. Each working key will turn green. "
                        "Some special keys (Fn, Windows) may not be detected; that is not a fault.")},
    "kb_count": {"es": "Teclas detectadas: {n} de {total}", "en": "Keys detected: {n} of {total}"},
    "kb_q": {"es": "¿Han respondido todas las teclas que has pulsado?", "en": "Did every key you pressed respond?"},

    # --- Ratón ---
    "mouse_intro": {"es": "Haz clic izquierdo, derecho y central (rueda), y mueve la rueda arriba y abajo dentro del recuadro.",
                    "en": "Left, right and middle click (wheel), and scroll up and down inside the box."},
    "mouse_left": {"es": "Clic izquierdo", "en": "Left click"},
    "mouse_right": {"es": "Clic derecho", "en": "Right click"},
    "mouse_middle": {"es": "Clic central", "en": "Middle click"},
    "mouse_wheel_up": {"es": "Rueda arriba", "en": "Wheel up"},
    "mouse_wheel_down": {"es": "Rueda abajo", "en": "Wheel down"},
    "mouse_double": {"es": "Doble clic", "en": "Double click"},
    "mouse_area": {"es": "Haz clic y desplaza aquí", "en": "Click and scroll here"},

    # --- USB ---
    "usb_intro": {"es": ("Conecta un pendrive en un puerto USB. El programa escribirá y leerá un archivo de prueba "
                         "de 64 MB y lo borrará después. Repite en cada puerto que quieras probar."),
                  "en": ("Plug a USB stick into a USB port. The program will write and read a 64 MB test file "
                         "and delete it afterwards. Repeat for each port you want to test.")},
    "usb_waiting": {"es": "Esperando un pendrive en el puerto {n}...", "en": "Waiting for a USB stick on port {n}..."},
    "usb_testing": {"es": "Probando {drive}...", "en": "Testing {drive}..."},
    "usb_result": {"es": "Puerto {n}: escritura {w:.0f} MB/s, lectura {r:.0f} MB/s ({kind})",
                   "en": "Port {n}: write {w:.0f} MB/s, read {r:.0f} MB/s ({kind})"},
    "usb_unplug": {"es": "Quita el pendrive y conéctalo en el siguiente puerto, o pulsa Terminar.",
                   "en": "Unplug the stick and plug it into the next port, or press Finish."},
    "usb_label": {"es": "Nombre del puerto (opcional, p. ej. «izquierdo trasero»):",
                  "en": "Port name (optional, e.g. \"left rear\"):"},
    "usb_error": {"es": "Error al probar el pendrive: {err}", "en": "Error testing the USB stick: {err}"},
    "usb_failed_port": {"es": "Este puerto no funciona", "en": "This port doesn't work"},
    "usb_kind_fast": {"es": "velocidad de USB 3", "en": "USB 3 speed"},
    "usb_kind_slow": {"es": "velocidad de USB 2 o pendrive lento", "en": "USB 2 speed or slow stick"},
}


def detect_language() -> str:
    try:
        loc = locale.getlocale()[0] or ""
    except Exception:
        loc = ""
    return "es" if loc.lower().startswith(("es", "spanish", "ca", "eu", "gl")) else "en"


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in ("es", "en") else "es"


def get_language() -> str:
    return _lang


def t(key: str, **kwargs) -> str:
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(_lang) or entry.get("es") or key
    return text.format(**kwargs) if kwargs else text


def tl(es: str, en: str) -> str:
    """Texto en línea para mensajes de detalle dentro de las pruebas."""
    return es if _lang == "es" else en
