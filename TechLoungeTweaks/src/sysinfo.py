"""System information via CIM/WMI, grouped the way people expect to read it."""

import json

from tweaks_engine import ps
from gpu_memory import adapters, dedicated_memory, format_memory


def _q(cmd):
    """Run a PowerShell expression and return parsed JSON (list of dicts)."""
    rc, out = ps(cmd + " | ConvertTo-Json -Depth 3 -Compress")
    out = (out or "").strip()
    if rc != 0 or not out or out.startswith("SUBPROCESS_ERROR"):
        return []
    try:
        data = json.loads(out)
    except Exception:
        return []
    if isinstance(data, dict):
        return [data]
    return data if isinstance(data, list) else []


def _gb(v, digits=1):
    try:
        return f"{float(v) / (1024 ** 3):.{digits}f} GB"
    except Exception:
        return "N/A"


def _s(v):
    if v is None or v == "":
        return "N/A"
    return str(v).strip()


def read_wmi(table, columns, namespace=r"root\cimv2"):
    """Only called with fixed read queries from the app, never bridge input."""
    import clr
    clr.AddReference("System.Management")
    from System.Management import ManagementObjectSearcher
    fields = columns.split(",")
    with ManagementObjectSearcher(namespace, f"SELECT {columns} FROM {table}") as searcher:
        with searcher.Get() as results:
            rows = []
            for item in results:
                with item:
                    rows.append({key: item[key] for key in fields})
            return rows


def win32(table, columns):
    try:
        return read_wmi(table, columns)
    except Exception:
        return _q(f"Get-CimInstance {table} | Select-Object {columns}")


def cpu():
    rows = win32("Win32_Processor", "Name,NumberOfCores,NumberOfLogicalProcessors,"
                 "MaxClockSpeed,L3CacheSize,SocketDesignation")
    out = []
    for r in rows:
        out.append([
            ("Name", _s(r.get("Name"))),
            ("Cores", _s(r.get("NumberOfCores"))),
            ("Logical processors", _s(r.get("NumberOfLogicalProcessors"))),
            ("Max clock speed", f"{_s(r.get('MaxClockSpeed'))} MHz"),
            ("L3 cache", f"{int(r.get('L3CacheSize') or 0) // 1024} MB"
             if r.get("L3CacheSize") else "N/A"),
            ("Socket", _s(r.get("SocketDesignation"))),
        ])
    return out


def mainboard():
    bb = win32("Win32_BaseBoard", "Manufacturer,Product")
    bios = win32("Win32_BIOS", "SMBIOSBIOSVersion,Manufacturer,ReleaseDate")
    b = bb[0] if bb else {}
    v = bios[0] if bios else {}
    date = _s(v.get("ReleaseDate"))
    if date and len(date) >= 8 and date[:8].isdigit():
        date = f"{date[6:8]}/{date[4:6]}/{date[0:4]}"
    return [[
        ("Manufacturer", _s(b.get("Manufacturer"))),
        ("Product", _s(b.get("Product"))),
        ("BIOS vendor", _s(v.get("Manufacturer"))),
        ("BIOS version", _s(v.get("SMBIOSBIOSVersion"))),
        ("BIOS date", date),
    ]]


def memory():
    total = win32("Win32_ComputerSystem", "TotalPhysicalMemory")
    sticks = win32("Win32_PhysicalMemory", "BankLabel,DeviceLocator,Capacity,"
                   "Speed,ConfiguredClockSpeed,Manufacturer,PartNumber")
    out = []
    if total:
        out.append([("Total capacity",
                     _gb(total[0].get("TotalPhysicalMemory"), 0)),
                    ("Modules", str(len(sticks)))])
    for s in sticks:
        out.append([
            ("Slot", _s(s.get("DeviceLocator") or s.get("BankLabel"))),
            ("Capacity", _gb(s.get("Capacity"), 0)),
            ("Rated speed", f"{_s(s.get('Speed'))} MT/s"),
            ("Running at", f"{_s(s.get('ConfiguredClockSpeed'))} MT/s"),
            ("Manufacturer", _s(s.get("Manufacturer"))),
            ("Part number", _s(s.get("PartNumber"))),
        ])
    return out


def graphics():
    rows = win32("Win32_VideoController", "Name,DriverVersion,PNPDeviceID,VideoProcessor,"
                 "CurrentHorizontalResolution,CurrentVerticalResolution,CurrentRefreshRate")
    available = adapters()
    out = []
    for r in rows:
        res = "N/A"
        if r.get("CurrentHorizontalResolution"):
            res = (f"{r['CurrentHorizontalResolution']}"
                   f" x {r['CurrentVerticalResolution']}"
                   f" @ {_s(r.get('CurrentRefreshRate'))} Hz")
        vram = dedicated_memory(r, available)
        out.append([
            ("Name", _s(r.get("Name"))),
            ("Driver version", _s(r.get("DriverVersion"))),
            ("Dedicated VRAM", format_memory(vram)),
            ("Processor", _s(r.get("VideoProcessor"))),
            ("Current mode", res),
        ])
    return out


def disk_inventory():
    return win32("Win32_DiskDrive", "Model,Size,InterfaceType,MediaType,Partitions")


_STORAGE = r"root\Microsoft\Windows\Storage"


def _physical_disks():
    columns = "FriendlyName,MediaType,BusType,HealthStatus"
    try:
        rows = read_wmi("MSFT_PhysicalDisk", columns, _STORAGE)
        for row in rows:
            row["MediaType"] = {0: "Unspecified", 3: "HDD", 4: "SSD", 5: "SCM"}[row["MediaType"]]
            row["BusType"] = {0: "Unknown", 1: "SCSI", 3: "ATA", 7: "USB", 8: "RAID", 10: "SAS",
                              11: "SATA", 12: "SD", 13: "MMC", 17: "NVMe"}[row["BusType"]]
            row["HealthStatus"] = {0: "Healthy", 1: "Warning", 2: "Unhealthy", 5: "Unknown"}[row["HealthStatus"]]
        return rows
    except Exception:
        # Let the Windows cmdlet format new or vendor-specific enum values.
        return _q("Get-PhysicalDisk | Select-Object " + columns)


def _volumes():
    columns = "DriveLetter,FileSystemLabel,FileSystem,Size,SizeRemaining"
    try:
        return [v for v in read_wmi("MSFT_Volume", columns, _STORAGE)
                if v.get("DriveLetter") and v["DriveLetter"] != "\0"]
    except Exception:
        return _q("Get-Volume | Where-Object DriveLetter | Select-Object " + columns)


def storage(disks=None):
    if disks is None:
        disks = disk_inventory()
    kind = {}
    for p in _physical_disks():
        kind[_s(p.get("FriendlyName"))] = (
            _s(p.get("MediaType")), _s(p.get("BusType")),
            _s(p.get("HealthStatus")))
    out = []
    for d in disks:
        model = _s(d.get("Model"))
        mt, bus, health = kind.get(model, ("N/A", "N/A", "N/A"))
        out.append([
            ("Model", model),
            ("Size", _gb(d.get("Size"), 0)),
            ("Type", mt if mt != "N/A" else _s(d.get("MediaType"))),
            ("Bus", bus if bus != "N/A" else _s(d.get("InterfaceType"))),
            ("Health", health),
            ("Partitions", _s(d.get("Partitions"))),
        ])
    for v in _volumes():
        out.append([
            ("Volume", f"{_s(v.get('DriveLetter'))}:  "
                       f"{v.get('FileSystemLabel') or ''}".strip()),
            ("File system", _s(v.get("FileSystem"))),
            ("Capacity", _gb(v.get("Size"))),
            ("Free", _gb(v.get("SizeRemaining"))),
        ])
    return out


def _adapters():
    try:
        rows = read_wmi("MSFT_NetAdapter", "Name,InterfaceDescription,NetworkAddresses,TransmitLinkSpeed,"
                        "DriverVersionString,InterfaceOperationalStatus,Hidden", r"root\StandardCimv2")
        active = []
        for row in rows:
            if row["Hidden"] or row["InterfaceOperationalStatus"] != 1:
                continue
            addresses = row.get("NetworkAddresses")
            if addresses:
                row["MacAddress"] = bytes.fromhex(addresses[0]).hex("-").upper()
            speed = row.get("TransmitLinkSpeed")
            if speed and 0 < speed < 2**64 - 1:
                for scale, unit in ((10**12, "Tbps"), (10**9, "Gbps"), (10**6, "Mbps"), (1000, "Kbps"), (1, "bps")):
                    if speed >= scale:
                        row["LinkSpeed"] = f"{speed / scale:.3g} {unit}"
                        break
            row["DriverVersion"] = row["DriverVersionString"]
            active.append(row)
        return active
    except Exception:
        return _q("Get-NetAdapter | Where-Object Status -eq 'Up' "
                  "| Select-Object Name,InterfaceDescription,MacAddress,LinkSpeed,DriverVersion")


def network():
    out = []
    for r in _adapters():
        out.append([
            ("Name", _s(r.get("Name"))),
            ("Adapter", _s(r.get("InterfaceDescription"))),
            ("MAC address", _s(r.get("MacAddress"))),
            ("Link speed", _s(r.get("LinkSpeed"))),
            ("Driver", _s(r.get("DriverVersion"))),
        ])
    return out


def windows():
    rows = win32("Win32_OperatingSystem", "Caption,Version,BuildNumber,OSArchitecture")
    r = rows[0] if rows else {}
    return [[
        ("Edition", _s(r.get("Caption"))),
        ("Version", _s(r.get("Version"))),
        ("Build", _s(r.get("BuildNumber"))),
        ("Architecture", _s(r.get("OSArchitecture"))),
    ]]


SECTIONS = [
    ("CPU", "▣", cpu),
    ("Mainboard", "▦", mainboard),
    ("Memory", "▤", memory),
    ("Graphics", "◧", graphics),
    ("Storage", "◫", storage),
    ("Network", "⊕", network),
    ("Windows", "■", windows),
]
