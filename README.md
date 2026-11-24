# TestPC Portable

Programa portable para comprobar a fondo un PC, ya sea tuyo o uno de segunda mano que vas a comprar. Lo llevas en un pendrive, lo abres sin instalar nada y en unos minutos te da una **nota del 0 al 10**, un **semáforo por componente** y un **informe PDF**.

Hecho por JosCB · Español e inglés · Modo oscuro · No envía ningún dato.

## Qué prueba

| Automático | Guiado (te pregunta) |
|---|---|
| Salud de los discos (SMART, desgaste, horas, errores) | Pantalla: píxeles muertos, manchas, degradados, bordes |
| Velocidad real de los discos (sin caché) | Altavoz izquierdo, derecho y barrido de frecuencias |
| Escaneo de superficie del disco (opcional, largo) | Micrófono: graba y te lo reproduce |
| Procesador: puntuación, estrés, temperatura y bajadas de velocidad | Webcam: todas, integradas y USB |
| Memoria RAM con varios patrones | Teclado completo (español) y teclado numérico |
| Batería: salud y ciclos | Ratón y touchpad: clics, doble clic y rueda |
| Wifi, Ethernet, Bluetooth e Internet | Puertos USB y tarjetas SD con pendrive: velocidad real |
| Lectores: SD, DVD, DNIe y huella | |
| Licencia de Windows, contraseña de BIOS, equipo de empresa (MDM), BitLocker, TPM y Secure Boot | |
| Controladores con error o que faltan | Pantalla táctil y lápiz (zonas, multitáctil y presión) |
| Temperaturas, ventiladores y voltajes reales (LibreHardwareMonitor) con gráfica | Salidas de vídeo: HDMI, DisplayPort, USB-C |
| Señal wifi, redes visibles y búsqueda de dispositivos Bluetooth | Toma de auriculares (izquierdo y derecho) |
| | Brillo de la pantalla y teclas de brillo, volumen y multimedia |
| | Gráfica: prueba 3D con puntuación, temperatura y detección de fallos de imagen |
| | Cargador y consumo real de la batería, con autonomía estimada |

El informe PDF lleva un **código QR de verificación**: al escanearlo con el móvil muestra el equipo, el número de serie, la fecha, la nota y un código que deben coincidir con lo impreso.

Hay dos modos: un **test rápido (~5 min)**, pensado para cuando estás delante del vendedor, y un **test completo (30-60 min)**, con estrés largo y más memoria comprobada. Las pruebas automáticas siguen en segundo plano mientras haces las guiadas.

Los informes se guardan en la carpeta `Informes`, junto al programa, y un `historial.csv` permite comparar todos los equipos que hayas probado.

## Descarga

En [Releases](../../releases) está `TestPC-Portable-Windows.zip`. Descomprímelo en un pendrive y abre `TestPC-Portable.exe`. Pedirá permisos de administrador para poder leer el SMART de los discos y la batería.

## Ejecutar desde el código

```
pip install -r requirements.txt
python main.py
```

## Compilar

GitHub Actions compila el `.exe` en cada cambio (`.github/workflows/build.yml`). Si creas una etiqueta `v0.1.0`, se publica sola en Releases.

## Licencia

Uso gratuito, prohibida su venta. Mira [LICENSE.md](LICENSE.md). Desarrollado con ayuda de IA (Claude).
