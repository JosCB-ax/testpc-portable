# TestPC Portable user manual

**Version 0.3** · [Versión en castellano](manual-es.md) · [Back to README](../README.md)

TestPC Portable gives a computer a thorough check, whether it's yours or a second-hand one you're about to buy, without installing anything. When it's done you get a **score from 0 to 10**, a **traffic light for each component** and a **PDF report** with a verification QR code.

## Contents

1. [What you need](#1-what-you-need)
2. [Download and first run](#2-download-and-first-run)
3. [The main window](#3-the-main-window)
4. [Running a test](#4-running-a-test)
5. [The tests, one by one](#5-the-tests-one-by-one)
6. [Understanding the results](#6-understanding-the-results)
7. [The PDF report and QR code](#7-the-pdf-report-and-qr-code)
8. [Comparing computers: the history](#8-comparing-computers-the-history)
9. [TestPC Live: booting from USB](#9-testpc-live-booting-from-usb)
10. [Tips for buying a used PC](#10-tips-for-buying-a-used-pc)
11. [Troubleshooting](#11-troubleshooting)
12. [Privacy and license](#12-privacy-and-license)

---

## 1. What you need

- A PC running **Windows 10 or 11** (for the regular version), or any PC that can boot from USB (for [TestPC Live](#9-testpc-live-booting-from-usb)).
- A **USB stick** to carry the program. Reports are saved on it.
- Optional, depending on what you want to test:
  - a second USB stick to check the USB ports,
  - headphones with a 3.5 mm jack,
  - a monitor or TV with an HDMI, DisplayPort or USB-C cable,
  - an SD card, a CD/DVD or a smart ID card for the readers,
  - the laptop's charger.

## 2. Download and first run

1. Go to the project's [Releases](https://github.com/joscb-ax/testpc-portable/releases) page and download `TestPC-Portable-Windows.zip`. The **"Última versión (pruebas)"** (latest test build) entry is updated with every change; numbered ones (`v0.3.0`…) are stable releases.
2. Unzip it onto a USB stick. You'll see:
   - `TestPC-Portable.exe`: the program.
   - `tools/`: helper tools to read the disks (`smartctl`) and sensors (`LibreHardwareMonitor`).
   - `README.md` and `LICENSE.md`.
3. Plug the stick into the PC you want to test and open `TestPC-Portable.exe`.
4. Windows will ask for **administrator rights**. Accept: without them the program still works, but it can't read the disks' SMART data or the battery, or run the surface scan. If it's missing them, an orange warning appears at the top.

> Nothing is installed and nothing on the computer is changed. The program only creates, next to the `.exe`, an `Informes` (reports) folder and a `testpc_ajustes.json` file that remembers your language and theme.

**Language:** on start it picks Spanish or English based on the Windows language. The **English / Español** button at the top right switches at any time.

**Theme:** the **☀ Light mode / 🌙 Dark mode** button toggles between them.

## 3. The main window

![TestPC main window, Computer tab (shown in Spanish)](img/testpc-live.png)

The detected computer's name is shown at the top. Below it there are four tabs:

| Tab | What it contains |
|---|---|
| **Computer** | The hardware inventory: manufacturer, model, serial number, OS, BIOS, processor, RAM, graphics, displays, disks, battery, network, audio, cameras, readers, USB, Bluetooth and security. Filled in automatically when the program opens. |
| **Tests** | The list of tests, each with a checkbox, its status and a progress bar. Tests are started here. |
| **Results** | The overall score, the verdict, details for each test, the PDF report button and the history of tested computers. |
| **About** | Version, license and where reports are saved. |

> Before you start, check the **Computer** tab: if the model, RAM or disk don't match what the seller told you, you already have a first clue.

## 4. Running a test

In the **Tests** tab there are three ways to start:

| Button | Duration | Use it for |
|---|---|---|
| **Quick test (~5 min)** | about 5 minutes plus the time you spend on guided tests | When you're in front of the seller. |
| **Full test (30-60 min)** | 30 to 60 minutes | A thorough check with a long stress test. |
| **Run selected** | varies | Only the tests you tick. Also tick **Full mode** to run them in their long version. |

The first two buttons tick every test **except** the disk surface scan and the real battery runtime test, because they take a long time. If you want them, tick them by hand and use **Run selected**.

### Quick vs. full

| Test | Quick | Full |
|---|---|---|
| Processor (stress) | 45 s | 10 min |
| RAM checked | 25% of free memory (max 2 GB) | 70% of free memory (max 24 GB) |
| Disk speed | 256 MB file | 1 GB file |
| 3D graphics | 45 s | 5 min |
| Charger and power draw | 1 min | 5 min |
| Bluetooth scan | 6 s | 10 s |
| Internet speed | 15 MB download | 50 MB download |

### What happens

1. The **automatic tests** start in the background and you'll see their bars move.
2. Meanwhile, the program opens the **guided tests** one after another. It asks you to look, listen or press something and answer **Yes** or **No**.
3. The processor test and the surface scan are left until last, so they don't slow down the guided tests.
4. When everything is done, the **Results** tab opens and the **PDF report is saved automatically** in the `Informes` folder.

You can skip any guided test (it's marked "Not tested" and doesn't affect the score) or press **Cancel** to stop everything.

## 5. The tests, one by one

### Automatic tests

| Test | What it does |
|---|---|
| **License, BIOS and locks** | Checks whether Windows is activated and whether the key is stored in the BIOS; whether there's a BIOS password (including Lenovo, HP and Dell ones); whether the computer belongs to a company (domain, MDM/Intune, Autopilot, Azure AD/Entra ID); whether Absolute/Computrace anti-theft is active; and the BitLocker, TPM and Secure Boot status. |
| **Replaced or non-original parts** | Looks for signs that the motherboard, battery, screen, disk or RAM aren't the factory ones. |
| **Drivers and faulty devices** | Lists devices with errors or missing drivers. A graphics card disabled on purpose (code 22) isn't counted as a fault. |
| **Disk health (SMART)** | Reads SMART data: reallocated sectors, SSD wear, power-on hours, errors. |
| **Battery** | Health (current capacity vs. original) and charge cycles. |
| **Temperatures, fans and voltages** | Reads real sensors with LibreHardwareMonitor and draws a chart. |
| **Graphics card** | Checks the graphics card is detected and working. |
| **Readers** | SD cards, DVD (reads part of the disc if one is inserted), smart ID card and fingerprint. |
| **Network, Wi-Fi and Bluetooth** | Network adapters, Wi-Fi signal and visible networks, Bluetooth device scan, Internet connection and download speed. |
| **Disk speed** | Writes and reads a temporary file, bypassing the cache, to measure real speed, then deletes it. |
| **Memory (RAM)** | Writes and checks several patterns in free memory. |
| **Processor: performance and stress** | Single-core and multi-core scores, and a stress test watching temperature and slowdowns (throttling). |
| **Disk surface scan** *(optional)* | Reads the whole disk, **without writing anything**, looking for unreadable or very slow sectors. It can take hours. |

### Guided tests

| Test | What you do |
|---|---|
| **Graphics: 3D test** | Watch the animation. The program measures the score and temperature and detects rendering errors. |
| **Screen** | Full-screen colours are shown. Look for fixed-colour dots (dead pixels), stains or bright areas on black. Click or Space for the next colour, Esc to exit. |
| **Touchscreen and pen** | Swipe through every circle, try several fingers and, if there's a pen, draw pressing harder and softer. |
| **Brightness and brightness keys** | Press the brightness keys. Then the program sets brightness to 10% and 100% and asks whether you noticed. |
| **Video outputs** | Plug a monitor into each output (HDMI, DisplayPort, USB-C, VGA…), one at a time. |
| **Speakers** | Set volume to medium. A beep on the left, on the right and a low-to-high sweep. |
| **Headphone jack** | Plug in headphones and say whether the beep plays on the correct side. |
| **Microphone** | Press Record, speak for 4 seconds and listen to the playback. |
| **Webcam** | Look at the image from each camera (built-in or USB). |
| **Keyboard** | Press every key: each working key turns green. Includes the numeric keypad. |
| **Mouse / touchpad** | Left, right, middle and double click, and scroll inside the box. |
| **USB ports** | Plug a stick into each port. A 64 MB file is written and read (then deleted), and it tells you whether the port runs at USB 3 or USB 2 speed. |
| **Charger and power draw** | Unplug the charger, wait, then plug it back in. It measures the power draw, estimates runtime and checks that it charges. |
| **Sleep and resume** | Press **Sleep now**: the computer goes to sleep and tries to wake itself after 30 s. Check that network, screen, keyboard and sound come back. |
| **Real battery runtime** *(optional)* | Unplug the charger and leave the laptop alone. Two modes: **Estimate** (drops 5%, 15-30 min) or **Full** (down to 10%, several hours). |

![Keyboard test (Spanish layout)](img/teclado.png)

> On the keyboard, some special keys (Fn, Windows) may not be detected. That's not a fault. The on-screen layout is Spanish.

## 6. Understanding the results

![Results tab (shown in Spanish)](img/resultados.png)

### The traffic light for each test

| Status | Meaning | Test score |
|---|---|---|
| 🟢 **OK** | All good. | 10 (or what the test calculates) |
| 🟠 **Check** | Something odd or below par. Read the details. | about 6 |
| 🔴 **Failed** | Fault or serious problem. | about 1.5 |
| 🔵 **Info** | Data only, not scored. | — |
| ⚪ **Not tested** | Skipped or not applicable (e.g. battery on a desktop). Not scored. | — |

Click the arrow next to each test to see the details. Tests with warnings or faults open automatically, and problems are marked with ⚠.

### The overall score

It's a weighted average: more important tests count more. For example, disk health counts three times as much as the network, and RAM and screen count more than the microphone. Tests that weren't run don't count.

| Score | Verdict |
|---|---|
| **8 to 10** (green) | Computer in good condition. |
| **6 to 8** (orange) | Acceptable, check the warnings. |
| **below 6** (red) | Computer with major faults. |

> **A single "Failed" caps the overall score at 6.** A faulty disk or RAM can't be offset by everything else.

## 7. The PDF report and QR code

The PDF is saved **automatically** when the tests finish. You can also create it with **Save PDF report** in the Results tab (it opens once saved). **Open reports folder** takes you to the folder.

- It's saved in `Informes`, next to the program, named `TestPC_<model>_<date>_<time>.pdf`.
- If the USB stick is write-protected, it's saved in `Documents\Informes`.
- It includes the score, the verdict, problems found, details for each test, charts and the full inventory.

**Verification QR code:** the report has a QR code and a code like `ABCD-1234-…`. Scanning it with a phone shows the computer, serial number, date, score, number of problems and that same code. If someone shows you a report, scan it: if the QR data doesn't match the printed report, it has been altered.

## 8. Comparing computers: the history

Each test run adds a line to `Informes/historial.csv` (opens in Excel or LibreOffice). At the bottom of **Results** you'll see the last 50 computers tested, with:

date · computer · score · CPU single · CPU multi · 3D graphics · disk MB/s · battery % · CPU max °C.

This lets you compare several laptops you're considering with the same tests.

## 9. TestPC Live: booting from USB

`TestPC-Live.iso` is a version that **boots from a USB stick**, without using the computer's Windows. It's useful for PCs without an operating system, with a broken disk or with a Windows password.

1. Write the ISO to a USB stick with [Rufus](https://rufus.ie) or [balenaEtcher](https://etcher.balena.io). (This erases the stick.)
2. Turn on the PC and press the boot menu key (**F12, F8, F11 or Esc**, depending on the brand). Choose the stick.
3. TestPC opens by itself, maximized.
4. **Right-click on the desktop** to connect to Wi-Fi or shut down.
5. The **Results** tab has two extra buttons:
   - **Copy reports to a USB stick**: plug in a **second** stick (FAT32, exFAT or NTFS) and reports are copied to a `TestPC-Informes` folder.
   - **Shut down**.

Limitations of the Live version:
- It can't check the Windows license or company locks, because they depend on Windows.
- Disk speed is measured **read-only**, so the computer's disk isn't touched.
- If the computer has a BIOS password, it may not let you boot from USB.

## 10. Tips for buying a used PC

1. Bring TestPC on a USB stick, a second stick, headphones and, if you can, an HDMI cable.
2. Ask the seller to have some battery charge **and** the charger.
3. Check the **Computer** tab against the listing.
4. Start the **Quick test** and do the guided tests while the automatic ones run.
5. Pay special attention to:
   - **License, BIOS and locks**: a company-managed computer (MDM, Autopilot, Azure AD, Computrace) or one with a BIOS password may lock itself when you reinstall Windows. Ask the seller to remove it **before** you pay.
   - **Disk health** and **Battery**: they're the most expensive to replace.
   - **Replaced parts**.
6. Keep the PDF: it's proof of the condition the computer was in when you bought it.

## 11. Troubleshooting

| Problem | Solution |
|---|---|
| Orange "No administrator rights" warning | Close it and open the `.exe` with right-click → *Run as administrator*. |
| The antivirus warns about or blocks something | LibreHardwareMonitor uses the WinRing0 driver to read sensors and some antivirus programs flag it. If blocked, the program still works with less temperature data. |
| Windows SmartScreen says "Windows protected your PC" | The program isn't signed. Click *More info* → *Run anyway*. |
| Disk speed says "not enough free space" | The drive needs at least 128 MB free. |
| The 3D test says "software (no acceleration)" | The graphics driver is missing. |
| Battery, charger or runtime show "Not tested" | It's a desktop or no battery is detected. |
| The charger "isn't charging" but the battery is between 55% and 95% | It may be a charge limit (battery care mode) set in the manufacturer's software. |
| The report isn't saved on the USB stick | If it's write-protected, look in `Documents\Informes`. |

### Running or building from source

If you'd rather not use the `.exe`:

```
pip install -r requirements.txt
python main.py
```

To build your own `.exe` on Windows, double-click `compilar.bat` (requires Python installed with *Add Python to PATH* ticked). The result is in `dist\TestPC-Portable.exe`.

## 12. Privacy and license

- **No data is sent.** It only uses the Internet in the network test, to check the connection and measure download speed (with Cloudflare's speed test server).
- Nothing is installed and the tested computer isn't modified. The test files it writes (disk and USB) are deleted afterwards.
- **Free to use, may not be sold.** See [LICENSE.md](../LICENSE.md).
- Includes unmodified `smartctl` (smartmontools, GPL v2) and `LibreHardwareMonitorLib` (MPL 2.0).
- Developed by JosCB with the help of artificial intelligence (Claude).
