"""Inventario del hardware. En Windows usa CIM/WMI mediante PowerShell; en Linux, psutil y /sys."""

import glob
import json
import os
import platform
import re

import psutil

from .i18n import t, tl
from .platform_utils import IS_LINUX, IS_WINDOWS, fmt_bytes, read_file, run

LAPTOP_CHASSIS = {8, 9, 10, 11, 12, 14, 18, 21, 30, 31, 32}

_WIN_SCRIPT = r"""
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$ErrorActionPreference='SilentlyContinue'
function S($b){ if($b){ (($b | ? { $_ -ne 0 } | % { [char]$_ }) -join '').Trim() } else { '' } }
$o = [ordered]@{}
$o.cs = Get-CimInstance Win32_ComputerSystem | Select Manufacturer,Model,PCSystemType,TotalPhysicalMemory,PartOfDomain,Domain,AdminPasswordStatus,PowerOnPasswordStatus
$o.enc = Get-CimInstance Win32_SystemEnclosure | Select ChassisTypes,SerialNumber
$o.bios = Get-CimInstance Win32_BIOS | Select Manufacturer,SMBIOSBIOSVersion,SerialNumber,@{n='Date';e={$_.ReleaseDate.ToString('yyyy-MM-dd')}}
$o.board = Get-CimInstance Win32_BaseBoard | Select Manufacturer,Product,SerialNumber
$o.os = Get-CimInstance Win32_OperatingSystem | Select Caption,Version,OSArchitecture,@{n='Install';e={$_.InstallDate.ToString('yyyy-MM-dd')}}
$o.cpu = @(Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed,VirtualizationFirmwareEnabled)
$o.ram = @(Get-CimInstance Win32_PhysicalMemory | Select Capacity,Speed,ConfiguredClockSpeed,Manufacturer,PartNumber,DeviceLocator,SMBIOSMemoryType)
$o.slots = (Get-CimInstance Win32_PhysicalMemoryArray | Measure-Object -Property MemoryDevices -Sum).Sum
$o.gpu = @(Get-CimInstance Win32_VideoController | Select Name,AdapterRAM,DriverVersion,CurrentHorizontalResolution,CurrentVerticalResolution,CurrentRefreshRate,Status,ConfigManagerErrorCode)
$ids = @(Get-CimInstance -Namespace root\wmi WmiMonitorID)
$sizes = @(Get-CimInstance -Namespace root\wmi WmiMonitorBasicDisplayParams)
$conn = @(Get-CimInstance -Namespace root\wmi WmiMonitorConnectionParams)
$o.monitors = @(for($i=0; $i -lt $ids.Count; $i++){
  $sz = $sizes | ? { $_.InstanceName -eq $ids[$i].InstanceName } | Select -First 1
  $cn = $conn | ? { $_.InstanceName -eq $ids[$i].InstanceName } | Select -First 1
  [pscustomobject]@{ Name=(S $ids[$i].UserFriendlyName); Maker=(S $ids[$i].ManufacturerName); Year=$ids[$i].YearOfManufacture;
    Week=$ids[$i].WeekOfManufacture; Product=(S $ids[$i].ProductCodeID);
    WidthCm=$sz.MaxHorizontalImageSize; HeightCm=$sz.MaxVerticalImageSize; Tech=$cn.VideoOutputTechnology }
})
$o.disks = @(Get-PhysicalDisk | Sort DeviceId | % { $rc = $_ | Get-StorageReliabilityCounter
  [pscustomobject]@{ Number=$_.DeviceId; Name=$_.FriendlyName; Media=[string]$_.MediaType; Bus=[string]$_.BusType; Size=$_.Size;
    Health=[string]$_.HealthStatus; Op=(($_.OperationalStatus | % { [string]$_ }) -join ', ');
    Temp=$rc.Temperature; TempMax=$rc.TemperatureMax; Wear=$rc.Wear; Hours=$rc.PowerOnHours;
    ReadErr=$rc.ReadErrorsUncorrected; WriteErr=$rc.WriteErrorsUncorrected; StartStop=$rc.StartStopCycleCount } })
$o.predict = @(Get-CimInstance -Namespace root\wmi MSStorageDriver_FailurePredictStatus | Select InstanceName,PredictFailure)
$o.parts = @(Get-Partition | ? { $_.DriveLetter } | Select @{n='Letter';e={[string]$_.DriveLetter}},DiskNumber)
$o.volumes = @(Get-CimInstance Win32_LogicalDisk | Select DeviceID,DriveType,FileSystem,Size,FreeSpace,VolumeName)
$o.batt = @(Get-CimInstance Win32_Battery | Select Name,EstimatedChargeRemaining,BatteryStatus)
$o.bstatic = @(Get-CimInstance -Namespace root\wmi BatteryStaticData | Select DesignedCapacity,DeviceName,@{n='Maker';e={$_.ManufactureName}},
  @{n='MDate';e={ try { ([datetime]$_.ManufactureDate).ToString('yyyy-MM-dd') } catch { '' } }})
$o.bfull = @(Get-CimInstance -Namespace root\wmi BatteryFullChargedCapacity | Select FullChargedCapacity)
$o.bcycle = @(Get-CimInstance -Namespace root\wmi BatteryCycleCount | Select CycleCount)
$classes = 'Camera','Image','SmartCardReader','Biometric','SDHost','CDROM','Bluetooth','AudioEndpoint','MEDIA','USB','Net','Keyboard','Mouse','HIDClass','DiskDrive'
$o.pnp = @(Get-CimInstance Win32_PnPEntity | ? { $classes -contains $_.PNPClass -or $_.ConfigManagerErrorCode -ne 0 } |
  Select Name,PNPClass,Status,ConfigManagerErrorCode,@{n='Id';e={$_.PNPDeviceID}})
$o.cdrom = @(Get-CimInstance Win32_CDROMDrive | Select Name,Drive,MediaLoaded)
$o.license = @(Get-CimInstance SoftwareLicensingProduct -Filter "PartialProductKey IS NOT NULL AND ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f'" | Select Name,LicenseStatus,Description)
$o.oem_key = [bool](Get-CimInstance SoftwareLicensingService).OA3xOriginalProductKey
$o.secureboot = try { Confirm-SecureBootUEFI } catch { $null }
$o.tpm = Get-CimInstance -Namespace root\cimv2\security\microsofttpm Win32_Tpm | Select IsEnabled_InitialValue,IsActivated_InitialValue,SpecVersion
$o.bitlocker = @(Get-CimInstance -Namespace root\cimv2\security\microsoftvolumeencryption Win32_EncryptableVolume | Select DriveLetter,ProtectionStatus)
$o.mdm = @(Get-ChildItem HKLM:\SOFTWARE\Microsoft\Enrollments | % { Get-ItemProperty $_.PSPath } | ? { $_.UPN } | Select UPN,ProviderID)
$o.autopilot = Get-ItemProperty HKLM:\SOFTWARE\Microsoft\Provisioning\Diagnostics\Autopilot | Select CloudAssignedTenantDomain,CloudAssignedTenantId
$o.dsreg = ((dsregcmd /status) -join "`n")
$o.absolute = @(Get-Service | ? { $_.Name -match '^(rpcnet|AbsoluteService|CTESPersistence|absolute)' -or $_.DisplayName -match 'Absolute|Computrace' } | Select Name,DisplayName,@{n='St';e={[string]$_.Status}})
$o.lenovo_pw = @(Get-CimInstance -Namespace root\wmi Lenovo_BiosPasswordSettings | Select PasswordState)
$o.hp_pw = @(Get-CimInstance -Namespace root\HP\InstrumentedBIOS HP_BIOSPassword | Select Name,IsSet)
$o.dell_pw = @(Get-CimInstance -Namespace root\dcim\sysman\wmisecurity PasswordObject | Select NameId,IsPasswordSet)
$o.net = @(Get-NetAdapter -Physical | Select Name,InterfaceDescription,Status,LinkSpeed,PhysicalMediaType)
$o | ConvertTo-Json -Depth 5 -Compress
"""


def _as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def collect() -> dict:
    """Devuelve los datos en bruto del equipo (independientes del idioma)."""
    data = {"platform": platform.system(), "machine": platform.machine()}
    if IS_WINDOWS:
        raw = run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-Command", _WIN_SCRIPT], timeout=180).strip()
        try:
            data["win"] = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data["win"] = {}
        for key in ("cpu", "ram", "gpu", "monitors", "disks", "predict", "parts", "volumes", "batt", "bstatic",
                    "bfull", "bcycle", "pnp", "cdrom", "license", "bitlocker", "mdm", "net", "absolute", "lenovo_pw", "hp_pw", "dell_pw"):
            data["win"][key] = _as_list(data["win"].get(key))
    elif IS_LINUX:
        data["linux"] = _collect_linux()
    data["psutil"] = _collect_psutil()
    return data


def _collect_psutil() -> dict:
    d = {"ram_total": psutil.virtual_memory().total,
         "cores": psutil.cpu_count(logical=False), "threads": psutil.cpu_count(logical=True)}
    try:
        f = psutil.cpu_freq()
        d["freq_max"] = f.max if f else None
    except Exception:
        d["freq_max"] = None
    try:
        b = psutil.sensors_battery()
        d["battery"] = {"percent": b.percent, "plugged": b.power_plugged} if b else None
    except Exception:
        d["battery"] = None
    d["partitions"] = []
    for p in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(p.mountpoint)
            if u.total < 1024 ** 3 or p.fstype in ("squashfs", "tmpfs", "overlay", "iso9660") or p.mountpoint.startswith("/run/live"):
                continue
            d["partitions"].append({"mount": p.mountpoint, "fs": p.fstype, "opts": p.opts,
                                    "total": u.total, "free": u.free})
        except Exception:
            continue
    d["nics"] = {name: {"up": st.isup, "speed": st.speed} for name, st in psutil.net_if_stats().items()}
    return d


def _collect_linux() -> dict:
    d = {}
    dmi = "/sys/class/dmi/id/"
    for k in ("sys_vendor", "product_name", "product_serial", "bios_vendor", "bios_version", "bios_date",
              "chassis_type", "board_vendor", "board_name"):
        d[k] = read_file(dmi + k)
    cpuinfo = read_file("/proc/cpuinfo")
    m = re.search(r"model name\s*:\s*(.+)", cpuinfo)
    d["cpu_name"] = m.group(1).strip() if m else platform.processor()
    d["os"] = ""
    osr = read_file("/etc/os-release")
    m = re.search(r'PRETTY_NAME="?([^"\n]+)', osr)
    if m:
        d["os"] = m.group(1)
    d["disks"] = []
    for dev in sorted(glob.glob("/sys/block/*")):
        name = os.path.basename(dev)
        if name.startswith(("loop", "ram", "zram", "dm-", "sr")):
            continue
        size = int(read_file(dev + "/size") or 0) * 512
        if size < 1024 ** 3:
            continue
        rot = read_file(dev + "/queue/rotational")
        model = read_file(dev + "/device/model") or name
        d["disks"].append({"Name": model, "Size": size, "Media": "HDD" if rot == "1" else "SSD",
                           "Bus": "NVMe" if name.startswith("nvme") else ("USB" if "usb" in os.path.realpath(dev) else "SATA"),
                           "dev": "/dev/" + name})
    d["batteries"] = []
    for bat in glob.glob("/sys/class/power_supply/BAT*"):
        full = read_file(bat + "/energy_full") or read_file(bat + "/charge_full")
        design = read_file(bat + "/energy_full_design") or read_file(bat + "/charge_full_design")
        d["batteries"].append({"full": int(full or 0), "design": int(design or 0),
                               "cycles": int(read_file(bat + "/cycle_count") or 0),
                               "model": read_file(bat + "/model_name"), "maker": read_file(bat + "/manufacturer")})
    d["gpu"] = [line.split(": ", 1)[-1] for line in run(["lspci"]).splitlines()
                if re.search(r"VGA|3D controller|Display", line)]
    d["cameras"] = [read_file(p + "/name") for p in sorted(glob.glob("/sys/class/video4linux/video*"))]
    d["usb"] = [line.split(": ", 1)[-1] for line in run(["lspci"]).splitlines() if "USB controller" in line]
    d["bluetooth"] = [os.path.basename(p) for p in glob.glob("/sys/class/bluetooth/hci*")]
    d["readers"] = [line for line in run(["lsusb"]).splitlines()
                    if re.search(r"card reader|smart ?card|fingerprint|SD", line, re.I)]
    d["optical"] = [os.path.basename(p) for p in glob.glob("/sys/block/sr*")]
    return d


# ---------------------------------------------------------------------------
# Datos derivados usados por las pruebas y el informe
# ---------------------------------------------------------------------------

def is_laptop(data: dict) -> bool:
    w = data.get("win")
    if w:
        cs = w.get("cs") or {}
        chassis = set(_as_list((w.get("enc") or {}).get("ChassisTypes")))
        return cs.get("PCSystemType") == 2 or bool(chassis & LAPTOP_CHASSIS)
    lx = data.get("linux")
    if lx:
        try:
            return int(lx.get("chassis_type") or 0) in LAPTOP_CHASSIS or bool(lx.get("batteries"))
        except ValueError:
            return bool(lx.get("batteries"))
    return bool(data.get("psutil", {}).get("battery"))


def pnp_by_class(data: dict, *classes) -> list:
    return [d for d in (data.get("win") or {}).get("pnp", []) if d.get("PNPClass") in classes]


def readers(data: dict) -> list:
    """Lista de (tipo, nombre, estado) de todos los lectores detectados."""
    out = []
    w = data.get("win")
    if w:
        for d in w.get("pnp", []):
            name = d.get("Name") or ""
            cls = d.get("PNPClass") or ""
            ok = (d.get("ConfigManagerErrorCode") or 0) == 0
            if cls == "SDHost" or re.search(r"\b(SD|MMC|card reader|lector de tarjetas|memory card)\b", name, re.I):
                kind = tl("Lector de tarjetas SD", "SD card reader")
            elif cls == "SmartCardReader" or re.search(r"smart ?card|tarjeta inteligente|DNIe", name, re.I):
                kind = tl("Lector de tarjetas inteligentes (DNIe)", "Smart card reader")
            elif cls == "Biometric" or re.search(r"fingerprint|huella", name, re.I):
                kind = tl("Lector de huellas", "Fingerprint reader")
            elif cls == "CDROM":
                kind = tl("Unidad óptica (CD/DVD/Blu-ray)", "Optical drive (CD/DVD/Blu-ray)")
            else:
                continue
            out.append((kind, name, ok))
        # Lectores multitarjeta USB aparecen como unidades de disco "Generic- SD/MMC"
        for d in w.get("pnp", []):
            name = d.get("Name") or ""
            if d.get("PNPClass") == "DiskDrive" and re.search(r"SD/MMC|Card Reader|MS/MS-Pro|xD|CF ", name, re.I):
                out.append((tl("Lector de tarjetas (USB/multitarjeta)", "Card reader (USB/multi-card)"), name, True))
    lx = data.get("linux")
    if lx:
        for line in lx.get("readers", []):
            out.append((tl("Lector", "Reader"), line, True))
        for o in lx.get("optical", []):
            out.append((tl("Unidad óptica", "Optical drive"), o, True))
    # quitar duplicados
    seen, uniq = set(), []
    for item in out:
        if (item[0], item[1]) not in seen:
            seen.add((item[0], item[1]))
            uniq.append(item)
    return uniq


def battery_info(data: dict):
    """Devuelve dict con design, full, cycles, health (%) o None si no hay batería."""
    w = data.get("win")
    if w:
        if not w.get("batt") and not w.get("bstatic"):
            return None
        design = sum(int(b.get("DesignedCapacity") or 0) for b in w.get("bstatic", []))
        full = sum(int(b.get("FullChargedCapacity") or 0) for b in w.get("bfull", []))
        cycles = max([int(b.get("CycleCount") or 0) for b in w.get("bcycle", [])] or [0])
        names = ", ".join(filter(None, (b.get("DeviceName") for b in w.get("bstatic", [])))) or \
            ", ".join(filter(None, (b.get("Name") for b in w.get("batt", []))))
        health = round(full * 100 / design, 1) if design and full else None
        return {"design": design, "full": full, "cycles": cycles, "health": health, "name": names}
    lx = data.get("linux")
    if lx and lx.get("batteries"):
        b = lx["batteries"][0]
        health = round(b["full"] * 100 / b["design"], 1) if b["design"] and b["full"] else None
        return {"design": b["design"], "full": b["full"], "cycles": b["cycles"], "health": health,
                "name": f'{b["maker"]} {b["model"]}'.strip()}
    if data.get("psutil", {}).get("battery"):
        return {"design": 0, "full": 0, "cycles": 0, "health": None, "name": ""}
    return None


def disks(data: dict) -> list:
    w = data.get("win")
    if w:
        return w.get("disks", [])
    lx = data.get("linux")
    return lx.get("disks", []) if lx else []


def summary_line(data: dict) -> str:
    w = data.get("win") or {}
    lx = data.get("linux") or {}
    cs = w.get("cs") or {}
    maker = cs.get("Manufacturer") or lx.get("sys_vendor") or ""
    model = cs.get("Model") or lx.get("product_name") or ""
    return f"{maker} {model}".strip() or platform.node()


# ---------------------------------------------------------------------------
# Secciones legibles para la pestaña "Equipo" y el informe
# ---------------------------------------------------------------------------

def build_sections(data: dict) -> list:
    """Lista de (título, [(etiqueta, valor), ...]) en el idioma activo."""
    ps = data.get("psutil", {})
    w = data.get("win")
    lx = data.get("linux") or {}
    unknown = t("inv_unknown")
    none = t("inv_none")
    sections = []

    # Equipo
    rows = []
    if w:
        cs, bios, enc, board, os_ = (w.get(k) or {} for k in ("cs", "bios", "enc", "board", "os"))
        rows += [(t("inv_manufacturer"), cs.get("Manufacturer") or unknown),
                 (t("inv_model"), cs.get("Model") or unknown),
                 (t("inv_serial"), bios.get("SerialNumber") or enc.get("SerialNumber") or unknown),
                 (tl("Placa base", "Motherboard"), f'{board.get("Manufacturer", "")} {board.get("Product", "")}'.strip() or unknown),
                 (t("inv_type"), t("inv_laptop") if is_laptop(data) else t("inv_desktop")),
                 (t("inv_os"), f'{os_.get("Caption", "")} {os_.get("OSArchitecture", "")} ({os_.get("Version", "")})'),
                 (tl("Windows instalado el", "Windows installed on"), os_.get("Install") or unknown),
                 (t("inv_bios"), f'{bios.get("Manufacturer", "")} {bios.get("SMBIOSBIOSVersion", "")} ({bios.get("Date", "")})')]
    else:
        rows += [(t("inv_manufacturer"), lx.get("sys_vendor") or unknown),
                 (t("inv_model"), lx.get("product_name") or unknown),
                 (t("inv_serial"), lx.get("product_serial") or unknown),
                 (t("inv_type"), t("inv_laptop") if is_laptop(data) else t("inv_desktop")),
                 (t("inv_os"), lx.get("os") or platform.platform()),
                 (t("inv_bios"), f'{lx.get("bios_vendor", "")} {lx.get("bios_version", "")} ({lx.get("bios_date", "")})')]
    sections.append((t("inv_system"), rows))

    # Procesador y memoria
    rows = []
    if w and w.get("cpu"):
        for c in w["cpu"]:
            rows.append((t("inv_cpu"), (c.get("Name") or "").strip()))
            rows.append((t("inv_cores"), f'{c.get("NumberOfCores")} / {c.get("NumberOfLogicalProcessors")}  ·  {c.get("MaxClockSpeed")} MHz'))
    else:
        rows.append((t("inv_cpu"), lx.get("cpu_name") or platform.processor() or unknown))
        rows.append((t("inv_cores"), f'{ps.get("cores")} / {ps.get("threads")}'))
    rows.append((t("inv_ram"), fmt_bytes(ps.get("ram_total"))))
    if w and w.get("ram"):
        for m in w["ram"]:
            speed = m.get("ConfiguredClockSpeed") or m.get("Speed")
            rows.append((f'  {m.get("DeviceLocator") or "Slot"}',
                         f'{fmt_bytes(m.get("Capacity"))} · {speed} MHz · {(m.get("Manufacturer") or "").strip()} {(m.get("PartNumber") or "").strip()}'))
        if w.get("slots"):
            rows.append((tl("Ranuras ocupadas", "Slots used"), f'{len(w["ram"])} / {w["slots"]}'))
    sections.append((tl("Procesador y memoria", "Processor and memory"), rows))

    # Gráfica y pantallas
    rows = []
    gpus = [g.get("Name") for g in (w or {}).get("gpu", [])] if w else lx.get("gpu", [])
    for g in (w or {}).get("gpu", []) if w else []:
        vram = g.get("AdapterRAM")
        res = ""
        if g.get("CurrentHorizontalResolution"):
            res = f' · {g["CurrentHorizontalResolution"]}x{g["CurrentVerticalResolution"]} @ {g.get("CurrentRefreshRate")} Hz'
        rows.append((t("inv_gpu"), f'{g.get("Name")}{" · " + fmt_bytes(vram) if vram and vram > 0 else ""}{res}'))
    if not w:
        rows += [(t("inv_gpu"), g) for g in gpus] or [(t("inv_gpu"), none)]
    for m in (w or {}).get("monitors", []):
        size = ""
        if m.get("WidthCm") and m.get("HeightCm"):
            inches = ((m["WidthCm"] ** 2 + m["HeightCm"] ** 2) ** 0.5) / 2.54
            size = f' · {inches:.1f}"'
        internal = tl(" (integrada)", " (built-in)") if m.get("Tech") in (11, 13, 0x80000000, -2147483648) else ""
        rows.append((t("inv_display"), f'{m.get("Maker", "")} {m.get("Name", "")}{size}{internal} · {m.get("Year") or ""}'.strip()))
    sections.append((tl("Gráfica y pantalla", "Graphics and display"), rows))

    # Discos
    rows = []
    for d in disks(data):
        extra = ""
        if d.get("Hours") is not None:
            extra += tl(f' · {d["Hours"]} h de uso', f' · {d["Hours"]} power-on h')
        if d.get("Health"):
            extra += f' · {d["Health"]}'
        rows.append((f'{d.get("Media") or ""} {d.get("Bus") or ""}'.strip() or t("inv_disks"),
                     f'{d.get("Name")} · {fmt_bytes(d.get("Size"))}{extra}'))
    for p in ps.get("partitions", []):
        rows.append((f'  {p["mount"]}', tl(f'{fmt_bytes(p["free"])} libres de {fmt_bytes(p["total"])} ({p["fs"]})',
                                          f'{fmt_bytes(p["free"])} free of {fmt_bytes(p["total"])} ({p["fs"]})')))
    sections.append((t("inv_disks"), rows or [(t("inv_disks"), none)]))

    # Batería
    b = battery_info(data)
    if b:
        rows = [(tl("Modelo", "Model"), b["name"] or unknown)]
        if b["health"] is not None:
            rows.append((tl("Salud", "Health"), f'{b["health"]} %  ({b["full"]} / {b["design"]} mWh)'))
        else:
            rows.append((tl("Salud", "Health"), tl("No disponible (prueba como administrador)", "Not available (run as administrator)")))
        if b["cycles"]:
            rows.append((tl("Ciclos de carga", "Charge cycles"), str(b["cycles"])))
        sections.append((t("inv_battery"), rows))

    # Periféricos
    rows = []
    if w:
        cams = [d.get("Name") for d in pnp_by_class(data, "Camera", "Image")]
        rows.append((t("inv_cameras"), ", ".join(cams) or none))
        audio = [d.get("Name") for d in pnp_by_class(data, "AudioEndpoint")]
        rows.append((t("inv_audio"), ", ".join(audio) or none))
        bt = [d.get("Name") for d in pnp_by_class(data, "Bluetooth") if "radio" in (d.get("Name") or "").lower()
              or "adapter" in (d.get("Name") or "").lower() or "adaptador" in (d.get("Name") or "").lower()]
        rows.append((t("inv_bluetooth"), ", ".join(bt) or (none if not pnp_by_class(data, "Bluetooth") else tl("Sí", "Yes"))))
        for n in w.get("net", []):
            rows.append((t("inv_network"), f'{n.get("InterfaceDescription")} · {n.get("Status")} {n.get("LinkSpeed") or ""}'.strip()))
        usb = [d.get("Name") for d in pnp_by_class(data, "USB") if re.search(r"host controller|controladora host|xHCI|eXtensible", d.get("Name") or "", re.I)]
        rows.append((t("inv_usb"), ", ".join(usb) or unknown))
    else:
        rows.append((t("inv_cameras"), ", ".join(lx.get("cameras", [])) or none))
        rows.append((t("inv_bluetooth"), ", ".join(lx.get("bluetooth", [])) or none))
        rows.append((t("inv_usb"), ", ".join(lx.get("usb", [])) or unknown))
        for name, st in ps.get("nics", {}).items():
            if name != "lo":
                rows.append((t("inv_network"), f'{name} · {"UP" if st["up"] else "DOWN"}'))
    rd = readers(data)
    rows += [(t("inv_readers"), f"{k}: {n}") for k, n, _ in rd] or [(t("inv_readers"), none)]
    sections.append((tl("Periféricos y conexiones", "Peripherals and connections"), rows))
    return sections
