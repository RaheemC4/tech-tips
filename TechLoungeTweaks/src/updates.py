"""Background release checks and transactional app/tool updates.

No network or subprocess work happens at import, construction or status reads.
The app's reviewed adapters are updated only by a complete app release.
"""
import copy
from concurrent.futures import Future
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import urllib.parse
import uuid
import zipfile
from update_lock import update_lease
import companion_signals
import openmouse_package

APP_REPO = 'RaheemC4/tech-tips'
RAW = 'https://raw.githubusercontent.com/' + APP_REPO + '/main/TechLoungeTweaks/'
TOOLS = {
    'driverbooster': dict(name='IObit Driver Booster', local=True, exe='DriverBooster.exe',
                         description='Open the supplied Driver Booster interface to review drivers.'),
    'treesize': dict(name='TreeSize Professional', local=True, exe='TreeSize.exe',
                     description='Explore folder sizes and find what is using disk space.'),
    'openmouse': dict(name='OpenMouse Desktop', repo=openmouse_package.REPO,
                      pattern=re.escape(openmouse_package.SETUP), exe=openmouse_package.EXE,
                      description='Configure supported mice and keyboards in the desktop app.'),
    'dlss': dict(name='DLSS Swapper', repo='beeradmoore/dlss-swapper',
                 pattern=r'DLSS\.Swapper-.+-portable\.zip', exe='DLSS Swapper.exe',
                 description='Manage game upscaling libraries using the complete official DLSS Swapper app.'),
    'bcu': dict(name='Bulk Crap Uninstaller', repo='BCUninstaller/Bulk-Crap-Uninstaller',
                pattern=r'BCUninstaller_.+_portable\.7z', exe='BCUninstaller.exe',
                description='Bulk uninstall apps and review leftovers in the full BCU interface. Includes its runtime.'),
    'nvpi': dict(name='NVIDIA Profile Inspector Revamped', repo='xHybred/NVIDIAProfileInspectorRevamped',
                 pattern=r'NVPI-R\.zip', exe='NVPI-R.exe', baseline='7.2.0.0',
                 description='Updates the Inspector used by the NVIDIA Profile page. Your profile and original-settings backup stay separate.'),
}
REVIEWED = {
    'win11debloat': ('Win11Debloat', 'Raphire/Win11Debloat', '2026.08.24'),
    'mas': ('Microsoft Activation Scripts', 'massgravel/Microsoft-Activation-Scripts', '3.12'),
}
MAX_DOWNLOAD = 1024 ** 3
MAX_EXPANDED = 3 * 1024 ** 3


def version(value):
    text = str(value).lstrip('vV')
    if not re.fullmatch(r'\d+(?:\.\d+)*', text):
        raise ValueError('Unrecognised release version; review the publisher release.')
    parts = [int(n) for n in text.split('.')]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def app_channel(build):
    channel = build.get('channel', 'stable')
    if channel not in ('stable', 'nuitka'):
        raise ValueError('Unknown app update channel.')
    return channel


def app_manifest(build):
    if app_channel(build) == 'stable':
        return get_json(RAW + 'release-v2.json')
    # Prereleases do not appear at /releases/latest. Only explicit Nuitka
    # metadata qualifies; an absent channel never falls back to stable.
    for page in range(1, 11):
        entries = get_json(f'https://api.github.com/repos/{APP_REPO}/releases?per_page=100&page={page}')
        for entry in entries:
            if entry.get('draft') or not entry.get('tag_name', '').startswith('nuitka-'):
                continue
            assets = [a for a in entry.get('assets', []) if a['name'] == 'nuitka-update.json']
            if len(assets) != 1:
                continue
            prefix = f'https://github.com/{APP_REPO}/releases/download/{entry["tag_name"]}/'
            if not assets[0]['browser_download_url'].startswith(prefix):
                raise ValueError('Unexpected Nuitka metadata source.')
            manifest = get_json(assets[0]['browser_download_url'])
            if app_channel(manifest) != 'nuitka' or not manifest['download_url'].startswith(prefix):
                raise ValueError('Nuitka release metadata has the wrong channel or source.')
            package = [a for a in entry.get('assets', []) if a['name'] == 'TechLoungeTweaks-Nuitka.zip']
            if (len(package) != 1 or package[0]['browser_download_url'] != manifest['download_url'] or
                    package[0].get('digest') != 'sha256:' + manifest['files']['TechLoungeTweaks/TechLoungeTweaks.zip']):
                raise ValueError('Nuitka release checksum does not match GitHub.')
            return manifest
        if len(entries) < 100:
            return build  # No channel release yet; stay on the current build.
    raise ValueError('Nuitka update lookup limit reached; current app unchanged.')


def newer_app(manifest, build):
    """Compare exact app contents, then release order; reject legacy ambiguity."""
    if app_channel(manifest) != app_channel(build):
        raise ValueError('App update belongs to a different channel.')
    if manifest.get('schema') != 2:
        raise ValueError('The publisher has not supplied current app update metadata yet.')
    for data in (manifest, build):
        if not re.fullmatch(r'[a-f0-9]{64}', data.get('app_revision', '')):
            raise ValueError('App release identity is unavailable.')
    if manifest['app_revision'] == build['app_revision']:
        return False
    remote = datetime.fromisoformat(manifest['built_utc'])
    local = datetime.fromisoformat(build['built_utc'])
    if remote.tzinfo is None or local.tzinfo is None:
        raise ValueError('App release timestamp must include a timezone.')
    return remote > local


def checked_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme != 'https' or p.username or p.password or p.port not in (None, 443) or p.hostname not in {
        'api.github.com', 'github.com', 'raw.githubusercontent.com',
        'release-assets.githubusercontent.com', 'objects.githubusercontent.com'}:
        raise ValueError('Download is not from an allowed official GitHub host.')
    return url


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def response(url):
    request = urllib.request.Request(checked_url(url), headers={
        'User-Agent': 'TechLoungeTweaks-Updater', 'Accept': 'application/vnd.github+json'})
    return urllib.request.build_opener(Redirects()).open(request, timeout=15)


def get_json(url):
    with response(url) as stream:
        data = stream.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise ValueError('Release metadata is too large.')
    return json.loads(data)


def _metadata_request(limit, query, arg):
    # ThreadPoolExecutor waits for outstanding requests at interpreter exit.
    # These read-only checks must not hold X open for a network timeout.
    result = Future()

    def run():
        try:
            with limit:
                result.set_result(query(arg))
        except Exception as exc:
            result.set_exception(exc)

    threading.Thread(target=run, daemon=True).start()
    return result


def release(repo):
    value = get_json('https://api.github.com/repos/' + repo + '/releases/latest')
    if value.get('draft') or value.get('prerelease'):
        raise ValueError('Only stable releases are supported.')
    return value


def asset_for(tool, data):
    matches = [a for a in data.get('assets', []) if re.fullmatch(tool['pattern'], a['name'], re.I)]
    if len(matches) != 1:
        raise ValueError('Publisher packaging changed; a compatible app update is required.')
    a = matches[0]
    if tool['repo'] == openmouse_package.REPO:
        openmouse_package.check_asset(data['tag_name'], a['browser_download_url'])
    prefix = 'https://github.com/' + tool['repo'].lower() + '/releases/download/'
    if not a['browser_download_url'].lower().startswith(prefix):
        raise ValueError('Asset does not belong to the configured publisher repository.')
    if not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', a.get('digest') or ''):
        raise ValueError('Publisher SHA-256 is unavailable; automatic installation is disabled.')
    return dict(url=a['browser_download_url'], sha256=a['digest'][7:], name=a['name'])


def download(asset, target, progress, cancel):
    expected = asset['sha256'].lower()
    if not re.fullmatch(r'[a-f0-9]{64}', expected):
        raise ValueError('Invalid download checksum.')
    digest = hashlib.sha256()
    start = time.monotonic()
    total = 0
    with response(asset['url']) as stream, target.open('wb') as output:
        size = int(stream.headers.get('Content-Length', 0))
        if size > MAX_DOWNLOAD:
            raise ValueError('Download exceeds size limit.')
        while True:
            if cancel.is_set():
                raise InterruptedError('Download cancelled; the previous version is unchanged.')
            if time.monotonic() - start > 900:
                raise TimeoutError('Download timed out; try again later.')
            chunk = stream.read(256 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_DOWNLOAD:
                raise ValueError('Download exceeds size limit.')
            output.write(chunk)
            digest.update(chunk)
            progress('Downloading', total / size if size else None)
    if digest.hexdigest() != expected:
        raise ValueError('Checksum mismatch; the previous version is unchanged.')


def safe_name(name):
    p = PureWindowsPath(name)
    if not name or p.is_absolute() or p.drive or p.root or '..' in p.parts or ':' in name:
        raise ValueError('Unsafe archive path.')
    for part in p.parts:
        if part.endswith((' ', '.')) or PureWindowsPath(part).is_reserved():
            raise ValueError('Unsafe Windows filename.')


def extract(archive, destination):
    if archive.suffix == '.7z':
        import py7zr
        with py7zr.SevenZipFile(archive) as source:
            entries = source.list()
            if len(entries) > 30000 or sum(e.uncompressed or 0 for e in entries) > MAX_EXPANDED:
                raise ValueError('Archive exceeds extraction limits.')
            for entry in entries:
                safe_name(entry.filename)
            if len({str(PureWindowsPath(e.filename)).lower() for e in entries}) != len(entries):
                raise ValueError('Duplicate archive paths.')
            # Reject all link/reparse entries before extracting any files.
            for entry in source.files:
                if entry.is_symlink or entry.is_junction:
                    raise ValueError('Archive links are not supported.')
        # Windows 11's libarchive supports the ARM64 filter in current BCU
        # packages. py7zr validates metadata first but cannot decode that filter.
        tar = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32/tar.exe'
        if not tar.is_file():
            raise ValueError('Windows archive support is missing (System32/tar.exe).')
        destination.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(tar), '-xf', str(archive), '-C', str(destination)],
                       check=True, capture_output=True, timeout=300, creationflags=0x08000000)
    else:
        with zipfile.ZipFile(archive) as source:
            entries = source.infolist()
            if len(entries) > 30000 or sum(e.file_size for e in entries) > MAX_EXPANDED:
                raise ValueError('Archive exceeds extraction limits.')
            seen = set()
            for entry in entries:
                safe_name(entry.filename)
                key = str(PureWindowsPath(entry.filename)).lower()
                if key in seen or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError('Duplicate paths or links in archive.')
                seen.add(key)
            source.extractall(destination)


def atomic_json(path, value):
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temp.write_text(json.dumps(value), encoding='utf-8')
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def prepare_bcu_settings(exe, current_version):
    """Use BCU's portable settings to skip onboarding without resetting preferences."""
    import xml.etree.ElementTree as ET
    folder=exe.parent
    if folder.name.startswith('win-') and (folder.parent/'BCUninstaller.exe').is_file():
        folder=folder.parent
    path=folder/'BCUninstaller.settings'
    if path.exists():
        try: root=ET.parse(path).getroot()
        except ET.ParseError: return  # Leave malformed user settings to BCU's recovery.
        if root.tag!='Settings': return
    else:
        root=ET.Element('Settings')
    first=root.find('MiscFirstRun')
    if first is not None and first.text=='False': return
    if first is None: first=ET.SubElement(root,'MiscFirstRun')
    first.text='False'
    if root.find('MiscVersion') is None:
        parts=str(current_version).lstrip('vV').split('.')
        ET.SubElement(root,'MiscVersion').text='.'.join((parts+['0']*4)[:4])
    temporary=path.with_suffix('.settings.tmp')
    ET.ElementTree(root).write(temporary,encoding='utf-8',xml_declaration=True)
    os.replace(temporary,path)


class UpdateManager:
    def __init__(self, root=None, build=None, bundle_root=None, bundle_manifest=None):
        self.root = Path(root or Path(os.environ.get('LOCALAPPDATA', tempfile.gettempdir())) / 'TechLoungeTweaks' / 'Updates')
        self.build = build or self._build_info()
        self.channel = app_channel(self.build)
        if self.channel == 'nuitka':
            self.root = self.root / 'nuitka'
        app_dir = Path(getattr(sys, '_tl_app_root', Path(sys.executable).parent)) if getattr(sys, 'frozen', False) else Path(__file__).parent.parent
        self.install_root = app_dir.parent.parent if app_dir.parent.name == 'versions' and (app_dir.parent.parent / 'current.txt').is_file() else None
        self.bundle_root = Path(bundle_root) if bundle_root else app_dir / 'resources/tools' if root is None else None
        self.bundle_manifest = bundle_manifest or Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'bundled-tools.json'
        self.bundles = {}
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.state = dict(checking=False, busy=False, restarting=False, checked=None, items=[], message='', progress=None)
        self.installed = {}
        self.offers = {}
        self.processes = {}
        self.startup_guards = {}
        self.started = False
        self.automatic = False
        self.auto_timer = None
        self.reopen_version = None

    @staticmethod
    def _build_info():
        try:
            return json.loads((Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'build-info.json').read_text())
        except (OSError, ValueError):
            return {'version': '0', 'built_utc': ''}

    def _installed_update(self):
        """A running desktop can predate the build already selected by the tray."""
        if not self.install_root:
            return None
        try:
            current = (self.install_root / 'current.txt').read_text().strip()
            if current == self.build.get('version') or not re.fullmatch(r'\d{4}\.\d{2}\.\d{2}\.\d{6}', current):
                return None
            folder = self.install_root / 'versions' / current
            if not (folder / 'TechLoungeTweaks.exe').is_file():
                return None
            info = json.loads((folder / '_internal/build-info.json').read_text())
            if info.get('version') == current and newer_app(info, self.build):
                return current
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        return None

    def status(self):
        with self.lock:
            state = copy.deepcopy(self.state)
        current = self._installed_update()
        if current:
            state.update(ready=True, ready_kind='installed')
            for row in state['items']:
                if row['id'] == 'app':
                    row.update(available=current, action=None, status='ready', check_error=False)
        return state

    def _set(self, **values):
        with self.lock:
            self.state.update(values)

    def start(self, manual=False, automatic=False):
        with self.lock:
            if self.state['busy'] or self.state['checking'] or self.state.get('restarting') or (self.started and not manual):
                return self.status_unlocked()
            self.started = True
            self.state.update(checking=True, message='Checking official publishers in the background…')
        threading.Thread(target=self._check, kwargs={'automatic': automatic}, daemon=True).start()
        return {'ok': True}

    def start_automatic(self):
        if self.automatic:
            return
        self.automatic = True
        self._automatic_tick()

    def _automatic_tick(self):
        if not self.automatic:
            return
        from tuning import playing
        paused = playing()
        if not paused:
            self.start(manual=True, automatic=True)
        self.auto_timer = threading.Timer(60 if paused else 15 * 60, self._automatic_tick)
        self.auto_timer.daemon = True
        self.auto_timer.start()

    def stop_automatic(self):
        self.automatic = False
        if self.auto_timer:
            self.auto_timer.cancel()

    def status_unlocked(self):
        return {'ok': False, 'message': 'A check or update is already active.'}

    def _load_inventory(self, *, strict=False):
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            inventory = json.loads((self.root / 'installed.json').read_text())
            if not isinstance(inventory, dict) or not all(isinstance(v, dict) for v in inventory.values()):
                raise ValueError('Invalid tool inventory.')
            self.installed = inventory
        except FileNotFoundError:
            self.installed = {}
        except (OSError, ValueError):
            if strict:
                raise
            self.installed = {}
        if self.bundle_root:
            try:
                self.bundles = json.loads(Path(self.bundle_manifest).read_text(encoding='utf-8'))
                for key, bundle in self.bundles.items():
                    if key not in TOOLS:
                        continue
                    bundled_path = (self.bundle_root / key / bundle['exe']).resolve()
                    if not bundled_path.is_relative_to(self.bundle_root.resolve()) or not bundled_path.is_file():
                        continue
                    old = self.installed.get(key, {})
                    if (TOOLS[key].get('local') or not old or old.get('bundle') or
                            (key == 'openmouse' and not self._tool_path(key)) or
                            not old.get('selected_previous') and version(bundle['version']) >= version(old['version'])):
                        self.installed[key] = dict(version=bundle['version'], bundle=True, folder=key, exe=bundle['exe'])
            except (OSError, ValueError, KeyError, TypeError):
                pass

    def _load(self):
        self._load_inventory()
        try:
            pending = json.loads((self.root / 'pending-app.json').read_text())
            path = (self.root / pending['folder']).resolve()
            kind = pending.get('kind', 'portable')
            metadata = path / ('installer.json' if kind == 'installer' else '_internal/build-info.json')
            executable = path / ('TechLoungeTweaks-Setup.exe' if kind == 'installer' else 'TechLoungeTweaks.exe')
            if path.is_relative_to(self.root.resolve()) and executable.is_file():
                info = json.loads(metadata.read_text())
                if newer_app(info, self.build):
                    self._set(ready=str(path), ready_kind=kind)
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def _check(self, include_app=True, automatic=False):
        items, offers = [], {}
        try:
            self._load()
            # Expose all installed launchers before the first network request.
            # Slow/offline publishers must not hold existing tools hostage.
            initial = [dict(id=k, name=t['name'], description=t['description'],
                            installed=self.installed.get(k, {}).get('version', t.get('baseline')),
                            launch=bool(self._tool_path(k)), local=bool(t.get('local')), action=None, message='Checking publisher…')
                       for k, t in TOOLS.items()]
            self._set(items=copy.deepcopy(initial))
            # Only independent metadata requests overlap. Preserve the tool
            # order, validation, and serial transactional installation.
            limit = threading.Semaphore(4)
            manifest_check = _metadata_request(limit, app_manifest, self.build) if include_app else None
            repos = [t['repo'] for t in TOOLS.values() if not t.get('local')]
            if include_app:
                repos.extend(repo for _, repo, _ in REVIEWED.values())
            checks = {repo: _metadata_request(limit, release, repo) for repo in dict.fromkeys(repos)}
            for key, tool in TOOLS.items():
                old = self.installed.get(key, {})
                row = dict(id=key, name=tool['name'], description=tool['description'],
                           installed=old.get('version', tool.get('baseline')), available=None, action=None,
                           launch=bool(self._tool_path(key)), rollback=bool(old.get('previous')), message='')
                try:
                    if tool.get('local'):
                        row['local'] = True
                        row['message'] = 'Included with Tech Lounge Tweaks. Updated with the app.'
                        items.append(row)
                        completed = {r['id'] for r in items}
                        self._set(items=copy.deepcopy(items + [r for r in initial if r['id'] not in completed]))
                        continue
                    data = checks[tool['repo']].result()
                    tag = data['tag_name']
                    row['available'] = tag
                    if key == 'openmouse' and tag == 'v' + str(row['installed']):
                        row['available'] = row['installed']
                    if not row['installed'] or version(tag) > version(row['installed']) or (
                            old and not row['launch'] and version(tag) == version(row['installed'])):
                        offers[key] = dict(asset_for(tool, data), version=tag)
                        row['action'] = 'Update' if row['installed'] else 'Repair'
                    row['message'] = ('Official stable release used by the NVIDIA Profile page.' if key == 'nvpi'
                                      else 'Official stable release. Opens in a floating window.')
                except Exception as exc:
                    row['message'] = 'Check unavailable: ' + str(exc)
                    row['check_error'] = True
                items.append(row)
                completed = {r['id'] for r in items}
                self._set(items=copy.deepcopy(items + [r for r in initial if r['id'] not in completed]))
            if include_app:
                row = dict(id='app', name='TechLoungeTweaks', installed=self.build.get('version'), action=None, status='checking',
                           message='The full app update includes tested Windows integrations.')
                try:
                    manifest = manifest_check.result()
                    is_new = newer_app(manifest, self.build)
                    row['available'] = manifest['version']
                    row['status'] = 'ready' if self.status().get('ready') else 'available' if is_new else 'current'
                    if is_new and not self.status().get('ready'):
                        sha = manifest['files']['TechLoungeTweaks/TechLoungeTweaks.zip']
                        url = manifest['download_url']
                        if not url.startswith('https://github.com/' + APP_REPO + '/releases/download/'):
                            raise ValueError('Unexpected app release download source.')
                        offers['app'] = dict(url=url, sha256=sha,
                                             version=manifest['built_utc'], app_revision=manifest['app_revision'], name='TechLoungeTweaks.zip')
                        row['action'] = 'Update' if getattr(sys, 'frozen', False) else None
                        if not getattr(sys, 'frozen', False):
                            offers.pop('app', None)
                            row['message'] = 'App replacement is available in the packaged app only.'
                    if manifest.get('distribution') == 'installer':
                        if 'app' in offers and self.install_root:
                            offer = offers['app']
                            published = release(APP_REPO)
                            if not any(a.get('browser_download_url') == offer['url'] and a.get('digest') == 'sha256:' + offer['sha256'] for a in published.get('assets', [])):
                                raise ValueError('GitHub release checksum does not match the app manifest yet.')
                            if automatic:
                                offers.pop('app')
                                row['action'] = None
                                # Wake the standard-user tray. The event carries no path
                                # or URL and the tray independently verifies both feeds.
                                try:
                                    companion_signals.signal('UpdateAvailable')
                                except (OSError, ImportError):
                                    pass  # Older companions check on their own timer.
                            offer['distribution'] = 'installer'
                            row['message'] = 'The tray installs the new version in the background.'
                        else:
                            offers.pop('app', None)
                            row['action'] = None
                            row['message'] = 'Updated through the installed app. Portable users: install the GitHub package once.'
                except Exception as exc:
                    offers.pop('app', None)
                    row['action'] = None
                    row['message'] = 'App check unavailable: ' + str(exc)
                    row.update(status='unavailable', check_error=True, available=None)
                items.append(row)
                for key, (name, repo, baseline) in REVIEWED.items():
                    row = dict(id=key, name=name, installed=baseline or 'Bundled', action=None)
                    try:
                        latest = checks[repo].result()['tag_name']
                        row['available'] = latest
                        row['message'] = ('New upstream release; requires a tested TechLoungeTweaks release.'
                                          if baseline and version(latest) > version(baseline) else
                                          'Updated through tested TechLoungeTweaks releases.')
                        if baseline is None:
                            row['message'] = 'Latest publisher release shown; bundled version is not recorded. Updated with the app.'
                    except Exception as exc:
                        row['message'] = 'Publisher check unavailable: ' + str(exc)
                    items.append(row)
            with self.lock:
                self.offers = offers
                message = 'App update ready. Restart to apply when your work is finished.' if self.state.get('ready') else 'Checks finished. Available updates install automatically.'
                self.state.update(items=items, checked=time.time(), message=message, check_failed=False)
        except Exception as exc:
            # An old offer must never become the result of a failed refresh.
            with self.lock:
                self.offers.clear()
                for row in self.state['items']:
                    row.update(action=None, check_error=True, message='Check unavailable')
                self.state.update(check_failed=True, message='Unable to check updates: ' + str(exc))
            return
        finally:
            self._set(checking=False)
        if automatic and self.automatic:
            from tuning import playing
            if not playing():
                self.apply_all()

    def apply_all(self, background=True):
        with self.lock:
            if self.state['busy'] or self.state['checking'] or self.state.get('restarting') or self.state.get('check_failed'):
                return self.status_unlocked()
            pending = {key: copy.deepcopy(offer) for key, offer in self.offers.items()}
            if not pending:
                failed = any(row.get('check_error') for row in self.state['items'])
                message = ('App update ready. Restart to apply.' if self.state.get('ready') else
                           'Some publishers could not be checked. Automatic checks will retry.' if failed else 'Everything is up to date.')
                self.state['message'] = message
                return {'ok': not failed, 'message': message}
            self.state.update(busy=True, active='all', progress=None, message='Updating app and tools…')
            self.cancel.clear()
        if background:
            threading.Thread(target=self._run_all, args=(pending,), daemon=True).start()
            return {'ok': True}
        return self._run_all(pending)

    def _run_all(self, pending):
        errors = {row['id']: row.get('message', 'Publisher check unavailable.') for row in self.status()['items'] if row.get('check_error')}
        try:
            # Stage the app last so tool updates finish before a silent restart.
            for key in sorted(pending, key=lambda key: key == 'app'):
                if self.cancel.is_set():
                    break
                self._set(active=key, progress=None)
                if not self._install(key, pending[key], batch=True):
                    errors[key] = self.status()['message']
            message = ('Updates cancelled; completed updates were kept.' if self.cancel.is_set() else
                       'Some updates are deferred or failed and will retry automatically.' if errors else
                       'App update ready. Restart to apply.' if self.status().get('ready') else
                       'Everything is up to date.')
            self._set(message=message, update_errors=errors)
            return {'ok': not errors and not self.cancel.is_set(), 'message': message}
        finally:
            self._set(busy=False, active=None, progress=None)

    def apply(self, key):
        with self.lock:
            if self.state['busy'] or self.state['checking'] or self.state.get('restarting') or key not in self.offers:
                return {'ok': False, 'message': 'Wait for checks to finish, then choose an available update.'}
            self.state.update(busy=True, active=key, progress=None, message='Preparing download…')
            offer = copy.deepcopy(self.offers[key])
            self.cancel.clear()
        threading.Thread(target=self._install, args=(key, offer), daemon=True).start()
        return {'ok': True}

    def _progress(self, message, fraction=None):
        self._set(message=message, progress=fraction)

    def _install(self, key, offer, batch=False):
        try:
            with update_lease(self.root):
                persisted = self.root / 'installed.json'
                if persisted.is_file():
                    # A different worker can update another tool during checks.
                    # Keep bundled entries even when absent from its inventory.
                    self._load_inventory(strict=True)
                running = self.processes.get(key)
                if running and running.poll() is None:
                    raise RuntimeError('Close ' + TOOLS[key]['name'] + ' before its update can finish.')
                old = self.installed.get(key)
                if key != 'app' and old and self._tool_path(key) and version(old['version']) >= version(offer['version']):
                    self._complete_offer(key, old['version'])
                    return True
                with tempfile.TemporaryDirectory(prefix='stage-', dir=self.root) as temporary:
                    stage = Path(temporary)
                    if key == 'openmouse':
                        openmouse_package.check_asset(offer['version'], offer['url'])
                    archive = stage / ('download.exe' if key == 'openmouse' else
                                       'download.7z' if offer['name'].lower().endswith('.7z') else 'download.zip')
                    download(offer, archive, self._progress, self.cancel)
                    if self.cancel.is_set():
                        raise InterruptedError('Update cancelled.')
                    self._progress('Verifying and unpacking…')
                    unpacked = stage / 'payload'
                    if key == 'openmouse':
                        app_hash = openmouse_package.unpack(archive, unpacked, offer['version'], self.cancel)
                        self._write_openmouse_source(unpacked, offer, app_hash)
                    else:
                        extract(archive, unpacked)
                    if self.cancel.is_set():
                        raise InterruptedError('Update cancelled.')
                    if key == 'app':
                        if self.install_root and offer.get('distribution') == 'installer':
                            archive.replace(self.root / 'pending-installer.zip')
                        self._stage_app(unpacked, offer)
                    else:
                        exe = [p for p in unpacked.rglob('*.exe') if p.name.lower() == TOOLS[key]['exe'].lower()]
                        if len(exe) > 1:
                            # Multi-architecture releases ship an official root
                            # launcher which selects the correct native binary.
                            root_exe = unpacked / TOOLS[key]['exe']
                            exe = [root_exe] if root_exe.is_file() else exe
                        if len(exe) != 1:
                            raise ValueError('Expected tool executable not found; publisher packaging may have changed.')
                        relative = exe[0].relative_to(unpacked)
                        target = self.root / (key + '-' + uuid.uuid4().hex)
                        shutil.move(str(unpacked), target)
                        old = self.installed.get(key)
                        record = dict(version=offer['version'], folder=target.name, exe=str(relative))
                        if key == 'openmouse':
                            record['sha256'] = app_hash
                        if old:
                            record['previous'] = {k: v for k, v in old.items() if k != 'previous'}
                        new = dict(self.installed, **{key: record})
                        atomic_json(self.root / 'installed.json', new)
                        self.installed = new
                        self._set(message=TOOLS[key]['name'] + ' is ready. Open it when you are ready; previous files were kept.')
                    self._complete_offer(key, offer['version'])
            return True
        except Exception as exc:
            self._set(message=str(exc))
            return False
        finally:
            if not batch:
                self._set(busy=False, active=None, progress=None)

    def _write_openmouse_source(self, folder, offer, app_hash):
        repo, tag = openmouse_package.REPO, offer['version']
        license_hash = self.bundles['openmouse']['license_sha256']
        download(dict(url=f'https://raw.githubusercontent.com/{repo}/{tag}/LICENSE', sha256=license_hash),
                 folder / 'UPSTREAM-LICENSE.txt', lambda *_: None, self.cancel)
        atomic_json(folder / 'UPSTREAM.json', dict(version=tag, repo=repo,
            source=f'https://github.com/{repo}/tree/{tag}', url=offer['url'],
            archive_sha256=offer['sha256'], exe=openmouse_package.EXE, sha256=app_hash,
            license_sha256=license_hash))

    def _stage_app(self, unpacked, offer):
        installer = offer.get('distribution') == 'installer'
        payload = unpacked if installer else unpacked / 'TechLoungeTweaks'
        required = ('TechLoungeTweaks-Setup.exe', 'installer.json') if installer else ('TechLoungeTweaks.exe', '_internal/build-info.json', 'resources/TechLoungeProfile.nip')
        if not all((payload / name).is_file() for name in required):
            raise ValueError('App package is incomplete; current app unchanged.')
        info = json.loads((payload / ('installer.json' if installer else '_internal/build-info.json')).read_text())
        if info['built_utc'] != offer['version'] or info.get('app_revision') != offer['app_revision']:
            raise ValueError('App package and release identity do not match. Check again later.')
        if not newer_app(info, self.build):
            raise ValueError('App package is not a newer release in this channel.')
        if installer:
            with (payload / 'TechLoungeTweaks-Setup.exe').open('rb') as stream:
                actual = hashlib.file_digest(stream, 'sha256').hexdigest()
            if actual != info.get('sha256'):
                raise ValueError('Installer checksum mismatch; current app unchanged.')
        target = self.root / ('app-' + uuid.uuid4().hex)
        shutil.move(str(payload), target)
        kind = 'installer' if installer else 'portable'
        atomic_json(self.root / 'pending-app.json', dict(folder=target.name, version=offer['version'], kind=kind))
        self._set(ready=str(target), ready_kind=kind, message='App update ready. Restart to apply.')

    def _complete_offer(self, key, installed):
        with self.lock:
            self.offers.pop(key, None)
            for row in self.state['items']:
                if row['id'] == key:
                    row.update(action=None, installed=installed, launch=key != 'app')
                    if key == 'app':
                        row.update(installed=self.build.get('version'), status='ready')
                    else:
                        row['rollback'] = bool(self.installed[key].get('previous'))

    def _tool_path(self, key):
        entry = self.installed.get(key, {})
        # Fixed bundles must never resolve through a writable update record.
        if TOOLS[key].get('local') or (key == 'openmouse' and entry.get('bundle')):
            if not self.bundle_root or key not in self.bundles:
                return None
            root = self.bundle_root.resolve()
            path = root / key / TOOLS[key]['exe']
            return path if path.is_file() and path.resolve() == path else None
        if not entry:
            return None
        if key == 'openmouse':
            folder = entry.get('folder', '')
            if (not isinstance(folder, str) or not re.fullmatch(r'openmouse-[0-9a-f]{32}', folder)
                    or entry.get('exe') != openmouse_package.EXE
                    or not re.fullmatch(r'v\d+\.\d+\.\d+', str(entry.get('version')))
                    or not re.fullmatch(r'[0-9a-f]{64}', str(entry.get('sha256')))):
                return None
            path = self.root.resolve() / folder / openmouse_package.EXE
            return path if path.is_file() and path.resolve() == path else None
        base = self.bundle_root if entry.get('bundle') else self.root
        if not base:
            return None
        path = (base / entry['folder'] / entry['exe']).resolve()
        if not path.is_relative_to(base.resolve()) or not path.is_file():
            return None
        return path

    def launch(self, key):
        if key not in TOOLS:
            return {'ok': False, 'message': 'Unknown tool.'}
        state = self.status()
        if state['busy'] and state.get('active') in (key, 'all'):
            return {'ok': False, 'message': 'This tool is being updated. It will be available shortly.'}
        persisted = self.root / 'installed.json'
        if persisted.is_file():
            self._load_inventory()
        path = self._tool_path(key)
        if not path:
            return {'ok': False, 'message': 'Install this tool first.'}
        process = self.processes.get(key)
        if process and process.poll() is None:
            return {'ok': True, 'pid': process.pid, 'folder': str(path.parent)}
        if TOOLS[key].get('local') or key == 'openmouse':
            from personal_tools import conflicting_copy, prepare_driverbooster
            managed = key == 'openmouse' and not self.installed[key].get('bundle')
            expected = (self.installed[key] if managed else self.bundles.get(key, {})).get('sha256')
            with path.open('rb') as stream:
                if not expected or hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                    return {'ok': False, 'message': 'The tool has changed. Restore a verified version before opening it.'}
            if managed:
                try:
                    openmouse_package.check_identity(path, self.installed[key]['version'].lstrip('v'))
                except (OSError, ValueError) as exc:
                    return {'ok': False, 'message': str(exc)}
            if conflicting_copy(path, include_same=key == 'openmouse'):
                return {'ok': False, 'message': 'Close the other ' + TOOLS[key]['name'] + ' copy first. TechLoungeTweaks only opens its supplied version.'}
            if key == 'driverbooster':
                prepare_driverbooster(defaults=Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'vendor/personal-tools/driverbooster.ini')
        if key == 'bcu':
            prepare_bcu_settings(path,self.installed[key]['version'])
        if key == 'nvpi':
            from nvpi_settings import prepare_window
            prepare_window(path)
        options = {}
        guard = None
        if os.name == 'nt':
            from tool_startup import StartupGuard
            guard = StartupGuard(key)
            startup = subprocess.STARTUPINFO()
            startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0  # Reveal only after the integrated surface is ready.
            options['startupinfo'] = startup
            options['creationflags'] = 0x00000004  # CREATE_SUSPENDED; guard is armed first.
        try:
            self.processes[key] = subprocess.Popen([str(path)], cwd=path.parent, **options)
            if guard:
                import ctypes
                from ctypes import wintypes
                guard.pid = self.processes[key].pid
                resume = ctypes.WinDLL('ntdll').NtResumeProcess
                resume.argtypes = [wintypes.HANDLE]; resume.restype = wintypes.LONG
                if resume(int(self.processes[key]._handle)) != 0:
                    self.processes[key].terminate()
                    raise RuntimeError('Could not start the integrated tool.')
                self.startup_guards[key] = guard
        except Exception:
            if guard: guard.close()
            raise
        return {'ok': True, 'pid': self.processes[key].pid, 'folder': str(path.parent)}

    def rollback(self, key):
        try:
            with update_lease(self.root):
                with self.lock:
                    if self.state['busy'] or self.state['checking']:
                        return {'ok': False, 'message': 'Wait for the current operation to finish.'}
                    persisted = self.root / 'installed.json'
                    if persisted.is_file():
                        self.installed = json.loads(persisted.read_text())
                    old = self.installed.get(key, {}).get('previous')
                    if not old:
                        return {'ok': False, 'message': 'No previous managed version is available.'}
                    if old.get('bundle') and self.bundles.get(key, {}).get('version') != old['version']:
                        return {'ok': False, 'message': 'That previous bundled version is no longer available.'}
                    current = self.installed[key]
                    new = dict(self.installed, **{key: dict(old, selected_previous=True, previous={k:v for k,v in current.items() if k != 'previous'})})
                    atomic_json(self.root / 'installed.json', new)
                    self.installed = new
        except (OSError, ValueError, RuntimeError) as exc:
            return {'ok': False, 'message': str(exc)}
        return self.start(manual=True)

    def _restart_installed(self):
        # Do not launch files from a per-user directory with admin rights.
        # A signal can only ask the tray to apply its verified release or open
        # the version it is already running. No executable path is passed.
        try:
            current = self._installed_update() or companion_signals.wait_for_installer(self._installed_update)
            if current:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if companion_signals.available('Reopen-' + current):
                        self.reopen_version = current
                        return {'ok': True}
                    time.sleep(.1)
        except (OSError, ImportError):
            pass
        self._set(restarting=False)
        return {'ok': False, 'message': 'The tray could not finish the update. Keep the companion running and try again.'}

    def finish_restart(self):
        if self.reopen_version:
            companion_signals.signal('Reopen-' + self.reopen_version)
            self.reopen_version = None

    def restart(self):
        state = self.status()
        ready = state.get('ready')
        if not ready or not getattr(sys, 'frozen', False):
            return {'ok': False, 'message': 'No app update is ready.'}
        if os.name == 'nt':
            import ctypes
            try:
                elevated = ctypes.windll.shell32.IsUserAnAdmin()
            except OSError:
                elevated = True
            if state.get('ready_kind') == 'installed' or (elevated and state.get('ready_kind') == 'installer' and self.install_root):
                with self.lock:
                    if self.state.get('restarting'):
                        return {'ok': False, 'message': 'Restart already in progress.'}
                    self.state['restarting'] = True
                return self._restart_installed()
            if elevated:
                return {'ok': False, 'message': 'Use the installed app to apply this update.'}
        if state.get('restarting'):
            return {'ok': True}
        try:
            path = Path(ready).resolve()
            installer = state.get('ready_kind') == 'installer'
            info = json.loads((path / ('installer.json' if installer else '_internal/build-info.json')).read_text())
            if not path.is_relative_to(self.root.resolve()) or not newer_app(info, self.build):
                raise ValueError('Update is not a newer release in this channel.')
            if installer:
                with (path / 'TechLoungeTweaks-Setup.exe').open('rb') as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                if not self.install_root or actual != info.get('sha256'):
                    raise ValueError('Installed-app update failed verification.')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return {'ok': False, 'message': 'App update rejected: ' + str(exc)}
        # Run the helper outside the app folder so none of its files are held open.
        helper = self.root / ('apply-' + uuid.uuid4().hex + '.ps1')
        shutil.copyfile(Path(sys._MEIPASS) / 'apply-update.ps1', helper)
        destination = self.install_root if installer else getattr(sys, '_tl_app_root', Path(sys.executable).parent)
        arguments = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(helper),
                     '-AppProcess', str(os.getpid()), '-Source', ready, '-Destination', str(destination)]
        if installer:
            arguments.append('-Installer')
        with self.lock:
            if self.state.get('restarting'):
                return {'ok': True}
            self.state['restarting'] = True
        try:
            subprocess.Popen(arguments, creationflags=0x08000000, cwd=self.root)
        except Exception:
            self._set(restarting=False)
            raise
        return {'ok': True}


def managed_inspector():
    """Resolve only our installed Inspector, without network access."""
    manager = UpdateManager()
    try:
        manager._load()
        return manager._tool_path('nvpi')
    except (OSError, ValueError, KeyError, TypeError):
        return None
