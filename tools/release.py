"""Build, document, package and optionally publish a personal Windows release."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'TechLoungeTweaks'
REMOTE = 'https://github.com/RaheemC4/tech-tips.git'
SKIP = {'build', 'dist', '__pycache__', '_to_delete', 'node_modules', '.build-venv', '.venv'}
REVIEW = APP / 'docs-review.json'
MANIFEST = APP / 'release-v2.json'
ARCHIVE = APP / 'TechLoungeTweaks.zip'
RESOURCE_ARCHIVE = None


def run(args, cwd=None, env=None):
    print('>', subprocess.list2cmdline([str(a) for a in args]), flush=True)
    subprocess.run([str(a) for a in args], cwd=cwd or ROOT, env=env, check=True)


def digest(path):
    data = path.read_bytes()
    if path.suffix.lower() in {'.py', '.js', '.html', '.css', '.md', '.json', '.txt', '.ps1', '.bat', '.spec', '.cs', '.rs', '.nsi'} or path.name in {'.gitignore', '.gitattributes', 'LICENSE'}:
        # Git may change text line endings on another development PC. Content
        # review stays valid, while ZIP and upstream CMD hashes remain exact.
        data = data.replace(b'\r\n', b'\n')
    return hashlib.sha256(data).hexdigest()


def files(folder, excluded=()):
    result = []
    for current, directories, names in os.walk(folder):
        # Prune build trees before traversal, including cloud-backed files.
        directories[:] = [name for name in directories if name not in SKIP
                          and (Path(current) / name).relative_to(folder).as_posix() not in excluded]
        for name in names:
            path = Path(current) / name
            if name not in SKIP and path.suffix not in {'.pyc', '.log', '.tmp'} and path.is_file():
                result.append(path)
    return sorted(result)


def doc_inputs():
    paths = files(APP / 'src') + files(APP / 'tools') + files(APP / 'tests')
    paths += [APP / 'README.md', ROOT / 'RELEASE-NOTES.md']
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def distributable_resource(relative):
    # Inspector writes personal profile backups beside its executable.
    path = Path(relative)
    return path.suffix.lower() != '.nip' or path.as_posix() == 'TechLoungeProfile.nip'


def app_revision():
    inputs = {p.relative_to(APP).as_posix(): digest(p) for p in files(APP / 'src')
              if p.name != 'build-info.json'}
    inputs['requirements-build.txt'] = digest(APP / 'requirements-build.txt')
    sources = [APP / 'resources', ROOT.parent / 'TechLoungeTweaks/resources']
    resource_dir = None if RESOURCE_ARCHIVE else next((p for p in sources if p.is_dir()), None)
    resource_archive = RESOURCE_ARCHIVE or ARCHIVE
    if resource_dir:
        inputs.update({'resources/' + p.relative_to(resource_dir).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in files(resource_dir, {"tools/bcu/win-arm64"})
                       if distributable_resource(p.relative_to(resource_dir))})
    elif resource_archive.exists():
        with zipfile.ZipFile(resource_archive) as archive:
            prefix = 'TechLoungeTweaks/resources/'
            inputs.update({n.removeprefix('TechLoungeTweaks/'): hashlib.sha256(archive.read(n)).hexdigest()
                           for n in archive.namelist() if n.startswith(prefix) and not n.endswith('/')
                           and distributable_resource(n[len(prefix):])})
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def record_review(update_build=False):
    if update_build:
        path = APP / 'src/build-info.json'
        revision = app_revision()
        try:
            current = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            current = {}
        # Reviewing docs or republishing identical software is not a new app.
        if current.get('app_revision') != revision:
            stamp = datetime.now(timezone.utc)
            path.write_text(json.dumps({'schema': 2, 'app_revision': revision,
                'version': stamp.strftime('%Y.%m.%d.%H%M%S'),
                'built_utc': stamp.isoformat()}, indent=2) + '\n', encoding='utf-8')
    REVIEW.write_text(json.dumps({'reviewed_utc': datetime.now(timezone.utc).isoformat(),
                                  'inputs': doc_inputs()}, indent=2) + '\n', encoding='utf-8')
    print('Recorded documentation review for the current source and README.')


def check_review():
    if not REVIEW.exists() or json.loads(REVIEW.read_text(encoding='utf-8')).get('inputs') != doc_inputs():
        raise RuntimeError('Source/docs changed since documentation review. Review README.md and '
                           'RELEASE-NOTES.md, update as needed, then run --record-doc-review. '
                           'A batch file cannot semantically review documentation.')


def browser_env():
    env = os.environ.copy()
    bundle = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies'
    node = env.get('NODE') or shutil.which('node')
    if not node and (bundle / 'node/bin/node.exe').exists():
        node = str(bundle / 'node/bin/node.exe')
    if not node:
        raise RuntimeError('Node.js not found. Install it or set NODE to node.exe.')
    if not env.get('PW'):
        candidates = [APP / 'node_modules/playwright', bundle / 'node/node_modules/playwright']
        env['PW'] = str(next((p for p in candidates if p.exists()), 'playwright'))
    if not env.get('CHROME'):
        candidates = [Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)')) /
                      'Microsoft/Edge/Application/msedge.exe',
                      Path(os.environ.get('ProgramFiles', 'C:/Program Files')) /
                      'Google/Chrome/Application/chrome.exe']
        browser = next((p for p in candidates if p.exists()), None)
        if not browser:
            raise RuntimeError('Edge/Chrome not found. Set CHROME to its executable.')
        env['CHROME'] = str(browser)
    return node, env


def copy_resources(destination):
    sources = [APP / 'resources', ROOT.parent / 'TechLoungeTweaks/resources']
    source = None if RESOURCE_ARCHIVE else next((p for p in sources if p.is_dir()), None)
    resource_archive = RESOURCE_ARCHIVE or ARCHIVE
    if source:
        # Do not hydrate BCU's unused ARM64 files for this x64 distribution.
        for path in files(source, {"tools/bcu/win-arm64"}):
            if not distributable_resource(path.relative_to(source)):
                continue
            target = destination / 'resources' / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    elif resource_archive.exists():
        with zipfile.ZipFile(resource_archive) as archive:
            prefix = 'TechLoungeTweaks/resources/'
            for entry in archive.infolist():
                if entry.is_dir() or not entry.filename.startswith(prefix):
                    continue
                relative = Path(entry.filename[len(prefix):])
                if relative.is_absolute() or '..' in relative.parts or ':' in str(relative):
                    raise RuntimeError('Invalid resource path in existing ZIP.')
                if not distributable_resource(relative):
                    continue
                target = destination / 'resources' / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(entry))
    if not (destination / 'resources/TechLoungeProfile.nip').exists():
        raise RuntimeError('NVIDIA resources missing. Keep the previous ZIP or provide App/resources.')
    trim_x64_resources(destination)


def trim_x64_resources(destination):
    """Remove only BCU's other architecture from the generated x64 package."""
    destination = Path(destination).resolve()
    bcu = destination / 'resources/tools/bcu'
    other = (bcu / 'win-arm64').resolve()
    if other.exists():
        if not other.is_relative_to(destination) or other != bcu / 'win-arm64':
            raise RuntimeError('Unexpected BCU ARM64 path; package unchanged.')
        if not (bcu / 'win-x64/BCUninstaller.exe').is_file():
            raise RuntimeError('BCU x64 payload missing; cannot trim other architectures.')
        shutil.rmtree(other)


def write_distribution(built, destination):
    """Explorer-compatible maximum Deflate compression and hidden support dirs."""
    built = Path(built).resolve()
    sys.path.insert(0, str(APP / 'src'))
    from package_layout import hide_support_folders
    hide_support_folders(built)
    with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in ('_internal', 'resources'):
            info = zipfile.ZipInfo('TechLoungeTweaks/' + name + '/')
            info.create_system = 0
            info.external_attr = 0x12  # DOS directory + hidden, preserved by Explorer.
            archive.writestr(info, b'')
        for path in files(built):
            relative = path.relative_to(built)
            if len(relative.parts) == 1 and relative.name != 'TechLoungeTweaks.exe':
                raise RuntimeError(f'Unexpected file beside launcher: {relative}')
            archive.write(path, 'TechLoungeTweaks/' + relative.as_posix())


def publish_files():
    paths = []
    for folder in ('src', 'tools', 'tests', 'docs'):
        paths += files(APP / folder)
    paths += [APP / name for name in ('README.md', 'docs-review.json', 'release.json', 'release-v2.json', 'requirements-build.txt')]
    paths += [ROOT / name for name in ('AGENTS.md', 'README.md', 'RELEASE-NOTES.md', 'HOW-TO-UPLOAD.txt',
                                      'PUSH-TO-GITHUB.bat', 'PREPARE-RELEASE.bat', '.gitignore', '.gitattributes')]
    paths += files(ROOT / 'tools')
    return paths


def verify_release():
    check_review()
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    for relative, expected in manifest['files'].items():
        path = ROOT / relative
        if not path.is_file() or digest(path) != expected:
            raise RuntimeError(f'Release file changed: {relative}. Run --prepare again.')
    paths = {p.relative_to(ROOT).as_posix() for p in publish_files() if p != MANIFEST}
    if manifest.get('schema') == 2:
        paths.add(ARCHIVE.relative_to(ROOT).as_posix())
    if paths != set(manifest['files']):
        raise RuntimeError('Release file list changed. Run --prepare again.')
    with zipfile.ZipFile(ARCHIVE) as archive:
        if archive.testzip():
            raise RuntimeError('ZIP integrity check failed.')
        if manifest.get('distribution') == 'installer':
            if set(archive.namelist()) != {'TechLoungeTweaks-Setup.exe', 'installer.json', 'INSTALL.txt'}:
                raise RuntimeError('Installer ZIP has unexpected contents.')
            setup = archive.read('TechLoungeTweaks-Setup.exe')
            info = json.loads(archive.read('installer.json'))
            if not setup.startswith(b'MZ') or hashlib.sha256(setup).hexdigest() != info['sha256']:
                raise RuntimeError('Installer checksum mismatch.')
            if any(info[k] != manifest[k] for k in ('version', 'built_utc', 'app_revision')):
                raise RuntimeError('Installer identity mismatch.')
            print('Release hashes and installer ZIP integrity verified.')
            return
        for name in ('_internal', 'resources'):
            if not archive.getinfo('TechLoungeTweaks/' + name + '/').external_attr & 2:
                raise RuntimeError('Support folders must be hidden in the distribution.')
        root_files = [n for n in archive.namelist() if not n.endswith('/') and n.count('/') == 1]
        if root_files != ['TechLoungeTweaks/TechLoungeTweaks.exe']:
            raise RuntimeError('Only the launcher may be a top-level file.')
        if manifest.get('schema') == 2:
            build = json.loads(archive.read('TechLoungeTweaks/_internal/build-info.json'))
            if any(build.get(k) != manifest.get(k) for k in ('version', 'built_utc', 'app_revision')):
                raise RuntimeError('Packaged app identity does not match the release manifest.')
            bundles = json.loads(archive.read('TechLoungeTweaks/_internal/bundled-tools.json'))
            for key, bundle in bundles.items():
                if 'TechLoungeTweaks/resources/tools/' + key + '/' + bundle['exe'] not in archive.namelist():
                    raise RuntimeError(f'Bundled {key} executable is missing.')
        for name in ['TechLoungeTweaks/TechLoungeTweaks.exe',
                     'TechLoungeTweaks/_internal/vendor/mas/LICENSE',
                     'TechLoungeTweaks/_internal/vendor/win11debloat/LICENSE',
                     'TechLoungeTweaks/_internal/debloat_bridge.ps1',
                     'TechLoungeTweaks/_internal/edition_bridge.ps1',
                     'TechLoungeTweaks/_internal/debloat_catalog.json',
                     'TechLoungeTweaks/resources/TechLoungeProfile.nip']:
            if name not in archive.namelist():
                raise RuntimeError(f'ZIP is missing {name}')
    print('Release hashes and ZIP integrity verified.')


def replace_archive(pending, destination):
    """Keep the previous installer or ZIP intact if Windows blocks replacement."""
    for attempt in range(5):
        try:
            os.replace(pending, destination)
            return
        except PermissionError:
            if attempt < 4:
                print(f'Windows is holding {destination.name}. Retrying shortly...', flush=True)
                time.sleep(attempt + 1)
    # Some cloud placeholders allow renaming but reject replacing in place.
    # Never truncate the existing ZIP or remove it before the new one is ready.
    backup = destination.with_name(destination.name + '.' + uuid.uuid4().hex + '.backup.tmp')
    moved = False
    try:
        if destination.exists():
            os.rename(destination, backup)
            moved = True
        os.replace(pending, destination)
    except OSError as exc:
        if moved:
            try:
                os.replace(backup, destination)
            except OSError:
                raise RuntimeError(f'Replacement blocked. Previous file is safe at {backup}. '
                                   f'The new file is at {pending}. Close any viewers and retry.') from exc
        raise RuntimeError(f'Windows blocked replacement of {destination}. Previous file retained. '
                           f'The new file is at {pending}. Close any viewers and run the BAT again.') from exc
    if moved:
        try:
            backup.unlink()
        except OSError:
            print(f'Updated {destination.name}. Windows still holds the old backup at {backup}')


def prepare(background_only=False):
    check_review()
    if app_revision() != json.loads((APP / 'src/build-info.json').read_text())['app_revision']:
        raise RuntimeError('App or bundled resources changed since review. Review and record the updated release before preparing.')
    node, env = browser_env()
    sys.path.insert(0, str(APP / 'tools'))
    from build_discord_launcher import build as build_discord_launcher
    launcher_dir = APP / 'src/build/discord-launcher'
    build_discord_launcher(launcher_dir)
    launcher_checks = build_discord_launcher(launcher_dir, checks=True)
    launcher_report = launcher_dir / 'checks.txt'
    run([launcher_checks, launcher_report])
    print(launcher_report.read_text(), flush=True)
    run([sys.executable, '-m', 'unittest', 'discover', '-s', APP / 'tests', '-v'])
    run([sys.executable, '-m', 'unittest', 'discover', '-s', ROOT / 'tools/tests', '-v'])
    run([node, '--check', APP / 'src/web/app-icons.js'])
    run([node, '--check', APP / 'src/web/app.js'])
    run([node, '--check', APP / 'src/web/updates.js'])
    run([node, APP / 'tools/test-updates-ui.js'], env=env)
    run([node, APP / 'tools/test-windows-setup-ui.js'], env=env)
    run([node, APP / 'tools/test-defender-removal-ui.js'], env=env)
    run([node, APP / 'tools/test-debloat-ui.js'], env=env)
    run([node, APP / 'tools/test-review-fixes-ui.js'], env=env)
    run([node, APP / 'tools/test-device-drivers-ui.js'], env=env)
    run([node, APP / 'tools/test-live-tweak-progress-ui.js'], env=env)
    run([sys.executable, ROOT / 'tools/test-tweak-progress.py'])
    run([node, ROOT / 'tools/test-tweak-progress-ui.js'], env=env)
    run([node, APP / 'tools/test-launch-ui.js'], env=env)
    run([node, APP / 'tools/test-sidebar-motion-ui.js'], env=env)
    run([node, APP / 'tools/test-compact-pages-ui.js'], env=env)
    run([node, APP / 'tools/test-utility-fit-ui.js'], env=env)
    run([node, APP / 'tools/test-tuning-ui.js'], env=env)
    run([node, APP / 'tools/test-nv-centre.js'], env=dict(env, NC_PYTHON=sys.executable))
    run([node, APP / 'tools/test-hardware-ui.js'], env=env)
    run([node, APP / 'tools/test-responsive-window-ui.js'], env=env)
    if background_only:
        print('DEFERRED: foreground native window and popup smoke tests (--background-only).', flush=True)
    else:
        run([sys.executable, APP / 'tools/smoke-close.py'])
        run([sys.executable, APP / 'tools/smoke-popup-motion.py'])
        run([sys.executable, APP / 'tools/smoke-floating-tools.py'])
        run([sys.executable, APP / 'tools/smoke-nvpi-startup.py'])
    run([node, APP / 'tools/make-screenshots.js'], env=env)
    readme = APP / 'README.md'
    shutil.copy2(readme, ROOT / 'README.md')
    run([sys.executable, '-m', 'PyInstaller', '--noconfirm', 'TechLoungeTweaks.spec'], APP / 'src')
    built = APP / 'src/dist/TechLoungeTweaks'
    run([sys.executable, APP / 'tools/build_scan.py', built])
    copy_resources(built)
    # Rebuild the portable preset even when resources came from a legacy archive.
    sys.path.insert(0, str(APP / 'src'))
    from nvprofile import export_nip, BALANCED
    preset = built / 'resources/TechLoungeProfile.nip'
    preset.write_bytes(export_nip({}, BALANCED))
    if set(built.rglob('*.nip')) != {preset}:
        raise RuntimeError('Unexpected NVIDIA profiles in the installer payload.')
    # OpenMouse ships inside the installer. A checkout with an older resource
    # archive must not silently produce a disabled launcher.
    bundle = json.loads((built / '_internal/bundled-tools.json').read_text())['openmouse']
    mouse = built / 'resources/tools/openmouse'
    for name, key in ((bundle['exe'], 'sha256'), ('UPSTREAM-LICENSE.txt', 'license_sha256')):
        item = mouse / name
        if not item.is_file() or hashlib.sha256(item.read_bytes()).hexdigest() != bundle[key]:
            raise RuntimeError('OpenMouse bundle missing or changed. Run TechLoungeTweaks/tools/bundle_openmouse.py and repeat review.')
    if json.loads((mouse / 'UPSTREAM.json').read_text(encoding='utf-8')) != bundle:
        raise RuntimeError('OpenMouse source reference does not match this release.')
    sys.path.insert(0, str(APP / 'tools'))
    from build_companion import build as build_companion
    from build_installer import build as build_installer, check as check_installer
    build_companion(built)
    check = build_companion(built, checks=True)
    report = APP / 'src/build/companion-check.txt'
    try:
        run([check, report])
        print(report.read_text(), flush=True)
    finally:
        check.unlink(missing_ok=True)
    run([sys.executable, APP / 'tools/check-packaged-https.py', built])
    if background_only:
        print('DEFERRED: native screenshot refresh; retaining the previously captured companion image.', flush=True)
    else:
        run([built / 'TechLounge.exe', '--preview', APP / 'docs/companion.png'])
    # Keep the last usable setup intact while the compiler writes the stub,
    # appends the payload and checks the resulting executable.
    setup = APP / 'TechLoungeTweaks-Setup.exe'
    staged = build_installer(built, APP / 'src/build/installer' / (uuid.uuid4().hex + '.exe'))
    check_installer(staged, None if background_only else APP / 'docs/installer.png')
    replace_archive(staged, setup)
    for relative in re.findall(r'!\[[^\]]*\]\((docs/[^)]+)\)', readme.read_text(encoding='utf-8')):
        if not (APP / relative).is_file():
            raise RuntimeError(f'README screenshot missing: {relative}')
    temporary = ARCHIVE.with_suffix('.zip.tmp')
    identity = json.loads((APP / 'src/build-info.json').read_text())
    with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_STORED) as archive:
        archive.write(setup, 'TechLoungeTweaks-Setup.exe')
        archive.writestr('installer.json', json.dumps({**identity, 'sha256': digest(setup)}))
        archive.writestr('INSTALL.txt', 'Run TechLoungeTweaks-Setup.exe to install Tech Lounge Tweaks.\r\n'
                          'This is an installer, not a portable app. Windows 11 x64.\r\n'
                          'The Start menu shortcut opens the installed app.\r\n')
    with zipfile.ZipFile(temporary) as archive:
        if archive.testzip():
            raise RuntimeError('New ZIP failed validation; previous archive retained.')
    replace_archive(temporary, ARCHIVE)
    manifest = {**json.loads((APP / 'src/build-info.json').read_text()), 'distribution': 'installer',
                'notes': (ROOT / 'RELEASE-NOTES.md').read_text(encoding='utf-8').strip(),
                'files': {p.relative_to(ROOT).as_posix(): digest(p)
                          for p in publish_files() if p != MANIFEST}}
    zip_hash = digest(ARCHIVE)
    manifest['files'][ARCHIVE.relative_to(ROOT).as_posix()] = zip_hash
    manifest['release_tag'] = 'app-' + manifest['version'] + '-' + zip_hash[:12]
    manifest['download_url'] = 'https://github.com/RaheemC4/tech-tips/releases/download/' + manifest['release_tag'] + '/TechLoungeTweaks.zip'
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    verify_release()
    if (ROOT.parent / 'TechLoungeTweaks').is_dir():
        personal = ROOT.parent / 'TechLoungeTweaks-Personal.zip'
        pending_personal = personal.with_suffix('.zip.tmp')
        shutil.copyfile(ARCHIVE, pending_personal)
        replace_archive(pending_personal, personal)
    print(f'READY: {ARCHIVE}\nRun TechLoungeTweaks-Setup.exe to install on each PC.')


def prepare_for_push():
    """Reuse only a byte-verified prepared release; changed inputs rebuild fully."""
    try:
        verify_release()
    except (OSError, ValueError, RuntimeError, KeyError, zipfile.BadZipFile):
        print('Prepared release is missing or changed; running full preparation.')
        prepare()
    else:
        print('Using the verified prepared release; no rebuild is needed.')


def push(remote=REMOTE):
    verify_release()
    workspace = Path(tempfile.mkdtemp(prefix='tech-lounge-publish-'))
    repo = workspace / 'repo'
    print(f'Publishing checkout: {repo}')
    run(['git', 'clone', '--branch', 'main', '--single-branch', remote, repo])
    run(['git', 'rm', '-r', '--ignore-unmatch', '--', 'TechLoungeTweaks', 'docs', 'tools'], repo)
    for source in publish_files():
        target = repo / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for source in files(APP / 'docs'):
        target = repo / 'docs' / source.relative_to(APP / 'docs')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    run(['git', 'add', '--', 'TechLoungeTweaks', 'docs', 'AGENTS.md', 'README.md', 'RELEASE-NOTES.md',
         'HOW-TO-UPLOAD.txt', 'PUSH-TO-GITHUB.bat', 'PREPARE-RELEASE.bat', '.gitignore', '.gitattributes', 'tools'], repo)
    diff = subprocess.run(['git', 'diff', '--cached', '--quiet'], cwd=repo)
    if diff.returncode == 0:
        print('Repository already matches this release.')
        if remote == REMOTE:
            from publish_asset import publish
            publish(repo, json.loads(MANIFEST.read_text(encoding='utf-8')), ARCHIVE)
        return
    if diff.returncode != 1:
        raise RuntimeError('Could not inspect staged changes.')
    for key, fallback in [('user.name', 'RaheemC4'), ('user.email', 'raheem@choudhurymail.com')]:
        existing = subprocess.run(['git', 'config', '--get', key], cwd=repo, capture_output=True)
        if existing.returncode:
            run(['git', 'config', key, fallback], repo)
    body = workspace / 'commit-message.txt'
    body.write_text('Tech Lounge Tweaks update ' + datetime.now().strftime('%Y-%m-%d') +
                    '\n\n' + (ROOT / 'RELEASE-NOTES.md').read_text(encoding='utf-8'), encoding='utf-8')
    run(['git', 'commit', '--file', body], repo)
    run(['git', 'push', 'origin', 'HEAD:main'], repo)
    if remote == REMOTE:
        from publish_asset import publish
        publish(repo, json.loads(MANIFEST.read_text(encoding='utf-8')), ARCHIVE)
    print('Push completed successfully.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for name in ('record-doc-review', 'prepare', 'push', 'verify', 'push-prepared'):
        modes.add_argument('--' + name, action='store_true')
    parser.add_argument('--remote', default=REMOTE, help='Override Git destination, including a local test repo.')
    parser.add_argument('--background-only', action='store_true',
                        help='Prepare without foreground native window smoke tests; reports them as deferred.')
    parser.add_argument('--resources-zip', type=Path,
                        help='Use bundled resources from this existing distribution ZIP instead of local resource folders.')
    args = parser.parse_args()
    if args.background_only and not args.prepare:
        parser.error('--background-only requires --prepare')
    try:
        if args.resources_zip:
            RESOURCE_ARCHIVE = args.resources_zip.resolve(strict=True)
            if RESOURCE_ARCHIVE == ARCHIVE.resolve():
                raise ValueError('Use a separate resource ZIP, not the distribution being rebuilt.')
        if args.record_doc_review:
            record_review(update_build=True)
        elif args.verify:
            verify_release()
        else:
            if args.push:
                prepare_for_push()
            elif not args.push_prepared:
                prepare(background_only=args.background_only)
            if args.push or args.push_prepared:
                push(args.remote)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'RELEASE FAILED: {exc}', file=sys.stderr)
        sys.exit(1)
