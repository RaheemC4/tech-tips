"""Launch the bundled, unmodified MAS tools in a visible console."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import threading


TOOLS = {
    "activate": ("HWID_Activation.cmd", "6828dcb2650fffde272b3af4a3c3ce1ca85130fd210232cb1f56c8299693ea2d"),
    "edition": ("Change_Windows_Edition.cmd", "2e3d1ab1ec9120b199578bfa144106e8fadaa6b9c7fba40d3bcc6c341532bfca"),
    "menu": ("MAS_AIO.cmd", "850f979665fb93999acae93f4790c1ff8ed2041532060b7966a121c2d29a0bfa"),
}


class WindowsSetup:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self._lock = threading.Lock()
        self._process = None

    def status(self):
        query = r"""
$ErrorActionPreference = 'Stop'
$os = Get-CimInstance Win32_OperatingSystem
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$activated = $null
$activationError = $null
try {
    $licenses = @(Get-CimInstance SoftwareLicensingProduct -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f'" |
        Where-Object { $_.PartialProductKey })
    $activated = @($licenses | Where-Object { $_.LicenseStatus -eq 1 }).Count -gt 0
} catch { $activationError = 'Windows licensing status could not be read.' }
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
[pscustomobject]@{
    name = $os.Caption; edition = $cv.EditionID
    version = $cv.DisplayVersion; build = $os.BuildNumber
    activated = $activated; activation_error = $activationError
} | ConvertTo-Json -Compress
"""
        try:
            powershell = str(Path(os.environ['SystemRoot']) / 'System32' /
                             'WindowsPowerShell' / 'v1.0' / 'powershell.exe')
            result = subprocess.run(
                [powershell, '-NoProfile', '-NonInteractive', '-Command', query],
                capture_output=True, text=True, encoding='utf-8', errors='replace',
                timeout=20, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if result.returncode:
                raise ValueError('Windows status query failed.')
            data = json.loads(result.stdout.lstrip('\ufeff').strip())
            if not isinstance(data, dict) or not data.get('name'):
                raise ValueError('Windows returned an incomplete status.')
            if data.get('activated') is not True and data.get('activated') is not False:
                data['activated'] = None
            return dict(data, ok=True)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            return {'ok': False, 'activated': None,
                    'message': f'Could not check Windows status: {exc}'}

    def editions(self):
        return self._edition_command('query')

    def _edition_command(self, mode, target=None):
        script = self.folder.parent.parent / 'edition_bridge.ps1'
        powershell = str(Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe')
        args = [powershell, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                '-File', str(script), '-Mode', mode]
        if target is not None:
            if not isinstance(target, str) or not target.isascii() or not target.isalnum():
                return {'ok': False, 'message': 'Invalid Windows edition.'}
            args += ['-Target', target]
        try:
            result = subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace',
                                    timeout=120 if mode == 'query' else 1800, creationflags=subprocess.CREATE_NO_WINDOW)
            for line in reversed(result.stdout.splitlines()):
                if line.startswith('TL_RESULT:'):
                    parsed = json.loads(line[len('TL_RESULT:'):])
                    if result.returncode: parsed['ok'] = False
                    return parsed
            return {'ok': False, 'message': 'Windows did not return an edition result. Check Windows servicing and try again.'}
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            return {'ok': False, 'message': 'Edition operation could not finish: ' + str(exc)}

    def change_edition(self, target, confirmed=False):
        if confirmed is not True:
            return {'ok': False, 'message': 'Confirm the target edition before changing Windows.'}
        if not self._lock.acquire(blocking=False):
            return {'ok': False, 'message': 'Another Windows setup operation is in progress.'}
        try:
            if self._process is not None and self._process.poll() is None:
                return {'ok': False, 'message': 'Finish the open activation tool first.'}
            return self._edition_command('apply', target)
        finally:
            self._lock.release()

    def launch(self, action):
        if not isinstance(action, str) or action not in TOOLS:
            return {"ok": False, "message": "Unknown Windows setup action."}
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return {"ok": False, "message": "A Windows setup tool is already open. Finish and close it first."}
            # The interactive menu is also useful when Windows is already activated.
            status = None if action == 'menu' else self.status()
            if action != 'menu' and not status.get('ok'):
                return status
            if action == 'activate':
                if status.get('activated') is True:
                    return {'ok': True, 'already_activated': True, 'status': status,
                            'message': 'Windows is already activated. No activation is needed.'}
                if status.get('activated') is not False:
                    return {'ok': False, 'status': status,
                            'message': 'Could not verify activation status. Use Refresh status and try again.'}
            filename, expected = TOOLS[action]
            script = self.folder / filename
            try:
                if hashlib.sha256(script.read_bytes()).hexdigest() != expected:
                    return {"ok": False, "message": "The bundled MAS script failed its integrity check. Restore it from your original build."}
                # cmd.exe expands percent variables even inside quotes. Refuse
                # those unusual install paths rather than interpret their text.
                if any(c in str(script) for c in '%"\r\n'):
                    return {"ok": False, "message": "Move the app to a folder without percent signs or quotes, then try again."}
                system32 = Path(os.environ["SystemRoot"]) / "System32"
                if action == 'menu':
                    # Keep shell input constant. Only the working directory comes
                    # from the install path. No remote bootstrap or menu selection.
                    powershell = system32 / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
                    self._process = subprocess.Popen(
                        [str(powershell), '-NoLogo', '-NoProfile', '-Command', r"& '.\MAS_AIO.cmd' -qedit"],
                        cwd=str(self.folder), creationflags=subprocess.CREATE_NEW_CONSOLE)
                    return {'ok': True, 'message': 'PowerShell opened. Choose an option in the MAS menu.'}
                cmd = str(system32 / "cmd.exe")
                # -qedit prevents MAS from detaching into a second console, so
                # our process handle guards both tools against concurrent runs.
                command = f'"{cmd}" /d /v:off /s /c ""{script}" -qedit"'
                self._process = subprocess.Popen(
                    command, executable=cmd, cwd=str(self.folder),
                    creationflags=subprocess.CREATE_NEW_CONSOLE,
                )
            except OSError as exc:
                return {"ok": False, "message": f"Could not open the bundled MAS tool: {exc}"}
            return {"ok": True, "status": status, "message": "MAS opened in a separate window. Follow its prompts and check the result there."}
