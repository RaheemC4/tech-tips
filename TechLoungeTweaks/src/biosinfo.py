"""Firmware / BIOS information, read-only.

Reads what Windows exposes about the firmware and reports whether the
board's vendor offers a *supported* WMI interface for changing BIOS
settings from Windows. It deliberately does not poke firmware directly.
"""

from tweaks_engine import ps, reg_get, HKLM
import json


def _ps_val(cmd):
    rc, out = ps(cmd)
    out = (out or "").strip()
    if rc != 0 or not out or "SUBPROCESS_ERROR" in out:
        return None
    return out.splitlines()[0].strip() if out else None


def collect():
    """Return a list of (label, value) plus a vendor-support verdict."""
    from sysinfo import win32, read_wmi

    def first(table, columns):
        return next(iter(win32(table, columns)), {})

    board = first("Win32_BaseBoard", "Manufacturer,Product")
    cpu = first("Win32_Processor", "Name,VirtualizationFirmwareEnabled")
    bios = first("Win32_BIOS", "SMBIOSBIOSVersion,ReleaseDate")
    system = first("Win32_ComputerSystem", "TotalPhysicalMemory,HypervisorPresent")
    module = first("Win32_PhysicalMemory", "ConfiguredClockSpeed,Speed")
    try:
        guard = read_wmi("Win32_DeviceGuard", "VirtualizationBasedSecurityStatus",
                         r"root\Microsoft\Windows\DeviceGuard")
        vbs = guard[0]["VirtualizationBasedSecurityStatus"]
    except Exception:
        vbs = None
    # Only these two checks require cmdlets. A failed query is not evidence
    # that a security feature is absent or turned off.
    rc, output = ps(r"""
$sb = 'Unknown'
$tpm = 'Unknown'
try { $sb = if (Confirm-SecureBootUEFI -ErrorAction Stop) {'On'} else {'Off'} } catch {}
try {
    $t = Get-Tpm -ErrorAction Stop
    if ($null -ne $t) {
        $tpm = if (!$t.TpmPresent) {'Not detected'} elseif ($t.TpmReady) {'Present and ready'} else {'Present, not ready'}
    }
} catch {}
@{sb=$sb; tpm=$tpm} | ConvertTo-Json -Compress
""")
    try:
        security = json.loads(output) if rc == 0 else {}
    except (ValueError, TypeError):
        security = {}
    if not isinstance(security, dict):
        security = {}

    ram = system.get("TotalPhysicalMemory")
    speed, rated = module.get("ConfiguredClockSpeed"), module.get("Speed")
    xmp = None
    if speed and rated:
        if speed > rated:
            xmp = "Likely on"
        elif speed == rated:
            xmp = "At JEDEC / rated speed"
    info = []

    info.append(("Motherboard",
                 " ".join(x for x in (board.get("Manufacturer"), board.get("Product")) if x) or "Unknown"))

    info.append(("CPU", cpu.get("Name") or "Unknown"))

    bios_v = bios.get("SMBIOSBIOSVersion")
    bios_d = bios.get("ReleaseDate")
    if bios_d and len(bios_d) >= 8 and bios_d[:8].isdigit():
        bios_d = f"{bios_d[6:8]}/{bios_d[4:6]}/{bios_d[0:4]}"
    info.append(("BIOS version",
                 " ".join(x for x in (bios_v, bios_d) if x) or "Unknown"))

    # Firmware mode: UEFI vs Legacy
    fw = reg_get(HKLM, r"SYSTEM\CurrentControlSet\Control", "PEFirmwareType")
    info.append(("Boot mode",
                 {1: "Legacy BIOS", 2: "UEFI"}.get(fw, "Unknown")))

    info.append(("Secure Boot", security.get("sb") or "Unknown"))
    info.append(("TPM", security.get("tpm") or "Unknown"))

    vt = cpu.get("VirtualizationFirmwareEnabled")
    if vt is True:
        vtxt = "Enabled in firmware"
    elif vt is False:
        vtxt = "Disabled in firmware"
    else:
        vtxt = "Hypervisor running" if system.get("HypervisorPresent") else "Unknown"
    info.append(("Virtualization (VT-x/SVM)", vtxt))

    info.append(("VBS", {2: "Running", 1: "Enabled, reboot pending", 0: "Not running"}.get(vbs, "Unknown")))

    info.append(("Memory", f"{ram / 2**30:.1f} GB"
                 + (f" @ {speed} MT/s" if speed else "") if ram else "Unknown"))

    info.append(("XMP / EXPO", xmp or "Unknown"))

    return info


VENDOR_WMI = {
    "dell":   ("root\\dcim\\sysman", "Dell BIOS WMI"),
    "hp":     ("root\\hp\\instrumentedbios", "HP BIOS WMI"),
    "hewlett": ("root\\hp\\instrumentedbios", "HP BIOS WMI"),
    "lenovo": ("root\\wmi", "Lenovo_SetBiosSetting"),
}


def vendor_support():
    """Detect an officially supported WMI BIOS-settings interface."""
    from sysinfo import win32
    both = " ".join(
        row.get("Manufacturer") or ""
        for table in ("Win32_ComputerSystem", "Win32_BaseBoard")
        for row in win32(table, "Manufacturer")
    ).lower()

    for key, (namespace, label) in VENDOR_WMI.items():
        if key in both:
            found = _ps_val(
                f"try {{ if (Get-CimClass -Namespace '{namespace}' "
                f"-ErrorAction Stop) {{'yes'}} }} catch {{ 'no' }}")
            if found == "yes":
                return True, label, namespace
            return False, label + " (not present on this machine)", namespace

    return False, None, None
