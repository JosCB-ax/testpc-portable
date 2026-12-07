# Manual de usuario de TestPC Portable

**Versión 0.3** · [English version](manual-en.md) · [Volver al README](../README.md)

TestPC Portable comprueba a fondo un ordenador, tuyo o uno de segunda mano que vas a comprar, sin instalar nada. Al terminar te da una **nota del 0 al 10**, un **semáforo por componente** y un **informe PDF** con código QR de verificación.

## Índice

1. [Qué necesitas](#1-qué-necesitas)
2. [Descarga y primer arranque](#2-descarga-y-primer-arranque)
3. [La ventana principal](#3-la-ventana-principal)
4. [Hacer un test](#4-hacer-un-test)
5. [Las pruebas, una por una](#5-las-pruebas-una-por-una)
6. [Entender los resultados](#6-entender-los-resultados)
7. [El informe PDF y el código QR](#7-el-informe-pdf-y-el-código-qr)
8. [Comparar equipos: el historial](#8-comparar-equipos-el-historial)
9. [TestPC Live: arrancar desde un USB](#9-testpc-live-arrancar-desde-un-usb)
10. [Consejos para comprar un PC de segunda mano](#10-consejos-para-comprar-un-pc-de-segunda-mano)
11. [Problemas frecuentes](#11-problemas-frecuentes)
12. [Privacidad y licencia](#12-privacidad-y-licencia)

---

## 1. Qué necesitas

- Un PC con **Windows 10 u 11** (para la versión normal) o cualquier PC que arranque desde USB (para [TestPC Live](#9-testpc-live-arrancar-desde-un-usb)).
- Un **pendrive** donde llevar el programa. Los informes se guardan en él.
- Opcional, según lo que quieras probar:
  - otro pendrive para comprobar los puertos USB,
  - unos auriculares con minijack de 3,5 mm,
  - un monitor o televisor con cable HDMI, DisplayPort o USB-C,
  - una tarjeta SD, un CD/DVD o el DNIe para los lectores,
  - el cargador del portátil.

## 2. Descarga y primer arranque

1. Ve a la página de [Releases](https://github.com/joscb-ax/testpc-portable/releases) del proyecto y descarga `TestPC-Portable-Windows.zip`. La entrada **«Última versión (pruebas)»** se actualiza con cada cambio; las que tienen número (`v0.3.0`…) son versiones cerradas.
2. Descomprime el zip en un pendrive. Verás:
   - `TestPC-Portable.exe`: el programa.
   - `tools/`: herramientas que usa para leer los discos (`smartctl`) y los sensores (`LibreHardwareMonitor`).
   - `README.md` y `LICENSE.md`.
3. Conecta el pendrive al PC que quieres probar y abre `TestPC-Portable.exe`.
4. Windows pedirá **permisos de administrador**. Acéptalos: sin ellos el programa funciona, pero no puede leer el SMART de los discos, la batería ni hacer el escaneo de superficie. Si no los tiene, verás un aviso naranja arriba.

> El programa no se instala ni cambia nada del equipo. Solo crea, junto al `.exe`, la carpeta `Informes` y un archivo `testpc_ajustes.json` donde recuerda el idioma y el tema.

**Idioma:** al abrirse elige castellano o inglés según el idioma de Windows. El botón **English / Español** de arriba a la derecha lo cambia en cualquier momento.

**Tema:** el botón **☀ Modo claro / 🌙 Modo oscuro** alterna entre los dos.

## 3. La ventana principal

![Ventana principal de TestPC, pestaña Equipo](img/testpc-live.png)

Arriba aparece el nombre del equipo detectado. Debajo hay cuatro pestañas:

| Pestaña | Qué tiene |
|---|---|
| **Equipo** | El inventario del hardware: fabricante, modelo, número de serie, sistema, BIOS, procesador, RAM, gráfica, pantallas, discos, batería, red, audio, cámaras, lectores, USB, Bluetooth y seguridad. Se rellena solo al abrir el programa. |
| **Pruebas** | La lista de pruebas, con una casilla para elegirlas, su estado y una barra de progreso. Aquí se lanzan los tests. |
| **Resultados** | La nota global, el veredicto, el detalle de cada prueba, el botón del informe PDF y el historial de equipos probados. |
| **Acerca de** | Versión, licencia y dónde se guardan los informes. |

> Antes de empezar, revisa la pestaña **Equipo**: si el modelo, la RAM o el disco no coinciden con lo que te ha dicho el vendedor, ya tienes una primera pista.

## 4. Hacer un test

En la pestaña **Pruebas** tienes tres formas de empezar:

| Botón | Duración | Para qué |
|---|---|---|
| **Test rápido (~5 min)** | unos 5 minutos más lo que tardes en las guiadas | Cuando estás delante del vendedor. |
| **Test completo (30-60 min)** | 30 a 60 minutos | Un repaso a fondo, con estrés largo. |
| **Ejecutar seleccionadas** | depende | Solo las pruebas que marques. Si marcas también **Modo completo**, se hacen en versión larga. |

Los dos primeros botones marcan todas las pruebas **excepto** el escaneo de superficie del disco y la autonomía real de la batería, porque tardan mucho. Si las quieres, márcalas a mano y usa **Ejecutar seleccionadas**.

### Qué cambia entre rápido y completo

| Prueba | Rápido | Completo |
|---|---|---|
| Procesador (estrés) | 45 s | 10 min |
| Memoria RAM comprobada | 25 % de la libre (máx. 2 GB) | 70 % de la libre (máx. 24 GB) |
| Velocidad de disco | archivo de 256 MB | archivo de 1 GB |
| Gráfica 3D | 45 s | 5 min |
| Cargador y consumo | 1 min | 5 min |
| Búsqueda de Bluetooth | 6 s | 10 s |
| Velocidad de Internet | descarga de 15 MB | descarga de 50 MB |

### Cómo transcurre

1. Las **pruebas automáticas** arrancan en segundo plano y verás avanzar sus barras.
2. A la vez, el programa te va abriendo las **pruebas guiadas** una tras otra. Te pide que mires, escuches o pulses algo y que contestes **Sí** o **No**.
3. El procesador y el escaneo de superficie se dejan para el final, para no ralentizar las guiadas.
4. Al terminar todo, se abre la pestaña **Resultados** y el **informe PDF se guarda solo** en la carpeta `Informes`.

Puedes saltar cualquier prueba guiada (se marca como «No probado», sin afectar a la nota) o pulsar **Cancelar** para parar todo.

## 5. Las pruebas, una por una

### Pruebas automáticas

| Prueba | Qué hace |
|---|---|
| **Licencia, BIOS y bloqueos** | Comprueba si Windows está activado y si la clave está en la BIOS; si hay contraseña de BIOS (incluidas las de Lenovo, HP y Dell); si el equipo es de una empresa (dominio, MDM/Intune, Autopilot, Azure AD/Entra ID); si tiene el antirrobo Absolute/Computrace; y el estado de BitLocker, TPM y Secure Boot. |
| **Piezas cambiadas o no originales** | Busca indicios de que la placa, la batería, la pantalla, el disco o la RAM no son los de fábrica. |
| **Controladores y dispositivos con error** | Lista los dispositivos con error o sin controlador. Una gráfica desactivada a propósito (código 22) no cuenta como fallo. |
| **Salud de los discos (SMART)** | Lee el estado SMART: sectores reasignados, desgaste del SSD, horas de uso, errores. |
| **Batería** | Salud (capacidad actual frente a la original) y ciclos de carga. |
| **Temperaturas, ventiladores y voltajes** | Lee los sensores reales con LibreHardwareMonitor y dibuja una gráfica. |
| **Tarjeta gráfica** | Comprueba que la gráfica está detectada y funcionando. |
| **Lectores** | Tarjetas SD, DVD (lee una parte del disco si hay uno), DNIe y huella. |
| **Red, wifi y Bluetooth** | Adaptadores de red, señal wifi y redes visibles, búsqueda de dispositivos Bluetooth, conexión a Internet y velocidad de descarga (descarga 15 MB, o 50 MB en modo completo). |
| **Velocidad de los discos** | Escribe y lee un archivo temporal sin usar la caché para medir la velocidad real, y lo borra. |
| **Memoria RAM** | Escribe y comprueba varios patrones en la memoria libre. |
| **Procesador: rendimiento y estrés** | Puntuación de un núcleo y de todos los núcleos, y una prueba de estrés vigilando temperatura y bajadas de velocidad (*throttling*). |
| **Escaneo de superficie del disco** *(opcional)* | Lee el disco entero, **sin escribir nada**, buscando sectores ilegibles o muy lentos. Puede tardar horas. |

### Pruebas guiadas

| Prueba | Qué tienes que hacer |
|---|---|
| **Gráfica: prueba 3D** | Mira la animación. El programa mide la puntuación y la temperatura y detecta si la imagen sale con errores. |
| **Pantalla** | Se muestran colores a pantalla completa. Busca puntos de color fijo (píxeles muertos), manchas o zonas claras en el negro. Clic o Espacio para el siguiente color, Esc para salir. |
| **Pantalla táctil y lápiz** | Pasa el dedo por todos los círculos, prueba con varios dedos y, si hay lápiz, dibuja apretando más y menos. |
| **Brillo y teclas de brillo** | Pulsa las teclas de brillo. Después el programa baja el brillo al 10 % y lo sube al 100 % y te pregunta si se ha notado. |
| **Salidas de vídeo** | Conecta un monitor a cada salida (HDMI, DisplayPort, USB-C, VGA…), una cada vez. |
| **Altavoces** | Sube el volumen a medias. Pitido por el izquierdo, por el derecho y barrido de graves a agudos. |
| **Toma de auriculares** | Conecta auriculares y di si el pitido suena por el lado correcto. |
| **Micrófono** | Pulsa Grabar, habla 4 segundos y escucha la grabación. |
| **Webcam** | Mira la imagen de cada cámara (integrada o USB). |
| **Teclado** | Pulsa todas las teclas: cada una que funcione se pone verde. Incluye teclado numérico. |
| **Ratón / touchpad** | Clic izquierdo, derecho, central, doble clic y rueda dentro del recuadro. |
| **Puertos USB** | Conecta un pendrive en cada puerto. Se escribe y lee un archivo de 64 MB (que luego se borra) y te dice si va a velocidad de USB 3 o USB 2. |
| **Cargador y consumo** | Desenchufa el cargador, espera y vuelve a enchufarlo. Mide el consumo, estima la autonomía y comprueba que carga. |
| **Suspensión y reanudación** | Pulsa **Suspender ahora**: el equipo se duerme e intenta despertarse solo a los 30 s. Comprueba que vuelven la red, la pantalla, el teclado y el sonido. |
| **Autonomía real de la batería** *(opcional)* | Desenchufa el cargador y deja el portátil solo. Hay dos modos: **Estimación** (baja un 5 %, 15-30 min) o **Completa** (hasta el 10 %, varias horas). |

![Prueba de teclado](img/teclado.png)

> En el teclado, algunas teclas especiales (Fn, Windows) pueden no detectarse. No es un fallo.

## 6. Entender los resultados

![Pestaña Resultados](img/resultados.png)

### El semáforo de cada prueba

| Estado | Significado | Nota de la prueba |
|---|---|---|
| 🟢 **Correcto** | Todo bien. | 10 (o la que calcule la prueba) |
| 🟠 **Revisar** | Algo raro o mejorable. Lee el detalle. | 6 aprox. |
| 🔴 **Fallo** | Avería o problema serio. | 1,5 aprox. |
| 🔵 **Información** | Solo datos, no puntúa. | — |
| ⚪ **No probado** | Se saltó o no aplica (por ejemplo, batería en un sobremesa). No puntúa. | — |

Haz clic en la flecha de cada prueba para ver el detalle. Las pruebas con avisos o fallos se abren solas y los problemas aparecen marcados con ⚠.

### La nota global

Es una media ponderada: las pruebas más importantes pesan más. Por ejemplo, la salud del disco pesa el triple que la red, y la RAM y la pantalla pesan más que el micrófono. Las pruebas no hechas no cuentan.

| Nota | Veredicto |
|---|---|
| **8 a 10** (verde) | Equipo en buen estado. |
| **6 a 8** (naranja) | Equipo aceptable, revisa los avisos. |
| **menos de 6** (rojo) | Equipo con fallos importantes. |

> **Si hay un solo «Fallo», la nota global no puede pasar de 6.** Un disco o una RAM averiados no se compensan con lo demás.

## 7. El informe PDF y el código QR

El PDF se guarda **automáticamente** al acabar las pruebas. También puedes generarlo con **Guardar informe PDF** en la pestaña Resultados (lo abre al guardarlo). **Abrir carpeta de informes** te lleva a la carpeta.

- Se guarda en `Informes`, junto al programa, con el nombre `TestPC_<modelo>_<fecha>_<hora>.pdf`.
- Si el pendrive está protegido contra escritura, se guarda en `Documentos\Informes`.
- Incluye la nota, el veredicto, los problemas encontrados, el detalle de cada prueba, gráficas y el inventario completo.

**Código QR de verificación:** el informe lleva un QR y un código del tipo `ABCD-1234-…`. Al escanearlo con el móvil aparecen el equipo, el número de serie, la fecha, la nota, el número de problemas y ese mismo código. Si alguien te enseña un informe, escanéalo: si los datos del QR no coinciden con lo impreso, el informe ha sido modificado.

## 8. Comparar equipos: el historial

Cada tanda de pruebas añade una línea a `Informes/historial.csv` (se abre con Excel o LibreOffice). En la parte de abajo de **Resultados** verás los últimos 50 equipos probados, con:

fecha · equipo · nota · CPU 1 núcleo · CPU multi · gráfica 3D · disco MB/s · batería % · temperatura máxima de la CPU.

Así puedes comparar varios portátiles que estés mirando con las mismas pruebas.

## 9. TestPC Live: arrancar desde un USB

`TestPC-Live.iso` es una versión que **arranca desde un pendrive**, sin usar el Windows del equipo. Sirve para PCs sin sistema, con el disco roto o con contraseña de Windows.

1. Graba la ISO en un pendrive con [Rufus](https://rufus.ie) o [balenaEtcher](https://etcher.balena.io). (Esto borra el pendrive.)
2. Enciende el PC y pulsa la tecla del menú de arranque (**F12, F8, F11 o Esc**, según la marca). Elige el pendrive.
3. TestPC se abre solo, a pantalla completa.
4. **Clic derecho en el escritorio** para conectar el wifi o apagar.
5. En la pestaña **Resultados** hay dos botones extra:
   - **Copiar informes a un pendrive**: conecta **otro** pendrive (FAT32, exFAT o NTFS) y se copian en la carpeta `TestPC-Informes`.
   - **Apagar el equipo**.

Limitaciones de la versión Live:
- No puede comprobar la licencia de Windows ni los bloqueos de empresa, porque dependen de Windows.
- La velocidad de disco se mide **solo leyendo**, para no tocar el disco del equipo.
- Si el equipo tiene contraseña de BIOS, puede que no te deje arrancar desde USB.

## 10. Consejos para comprar un PC de segunda mano

1. Lleva TestPC en un pendrive, otro pendrive, auriculares y, si puedes, un cable HDMI.
2. Pide al vendedor que el portátil tenga algo de batería **y** su cargador.
3. Mira la pestaña **Equipo** y compara con el anuncio.
4. Lanza el **Test rápido** y haz las pruebas guiadas mientras corren las automáticas.
5. Presta especial atención a:
   - **Licencia, BIOS y bloqueos**: un equipo de empresa (MDM, Autopilot, Azure AD, Computrace) o con contraseña de BIOS puede quedarse bloqueado al reinstalar Windows. Pide al vendedor que lo quite **antes** de pagar.
   - **Salud del disco** y **Batería**: son lo que más dinero cuesta cambiar.
   - **Piezas cambiadas**.
6. Guarda el PDF: te sirve de justificante del estado en el que lo compraste.

## 11. Problemas frecuentes

| Problema | Solución |
|---|---|
| Aviso naranja «Sin permisos de administrador» | Cierra y abre el `.exe` con clic derecho → *Ejecutar como administrador*. |
| El antivirus avisa o bloquea algo | LibreHardwareMonitor usa el controlador WinRing0 para leer los sensores y algunos antivirus lo marcan. Si se bloquea, el programa sigue funcionando con menos datos de temperatura. |
| Windows SmartScreen dice «Windows protegió su PC» | El programa no está firmado. Pulsa *Más información* → *Ejecutar de todas formas*. |
| La velocidad de disco dice «sin espacio libre suficiente» | Hace falta al menos 128 MB libres en esa unidad. |
| La prueba 3D dice «sin aceleración (por software)» | Falta el controlador de la gráfica. |
| La batería, el cargador o la autonomía salen como «No probado» | Es un sobremesa o no se detecta batería. |
| El cargador «no carga» pero la batería está entre 55 % y 95 % | Puede ser un límite de carga activado (modo cuidado de batería) en el software del fabricante. |
| No se guarda el informe en el pendrive | Si está protegido contra escritura, búscalo en `Documentos\Informes`. |

### Ejecutar o compilar desde el código

Si prefieres no usar el `.exe`:

```
pip install -r requirements.txt
python main.py
```

Para crear tu propio `.exe` en Windows, haz doble clic en `compilar.bat` (necesita Python instalado con la opción *Add Python to PATH*). El resultado queda en `dist\TestPC-Portable.exe`.

## 12. Privacidad y licencia

- **No envía ningún dato.** Solo usa Internet en la prueba de red, para comprobar la conexión y medir la velocidad de descarga (con el servidor de pruebas de Cloudflare).
- No instala nada ni modifica el equipo probado. Los archivos de prueba que escribe (disco y USB) se borran al terminar.
- **Uso gratuito, prohibida su venta.** Consulta [LICENSE.md](../LICENSE.md).
- Incluye `smartctl` (smartmontools, GPL v2) y `LibreHardwareMonitorLib` (MPL 2.0) sin modificar.
- Desarrollado por JosCB con ayuda de inteligencia artificial (Claude).
