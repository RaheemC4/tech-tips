"""Stage the reviewed OpenMouse Desktop binary without running its installer."""
import json
from pathlib import Path
import sys
import tempfile
import threading

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP / 'src'))
import openmouse_package
import updates


def bundle():
    record = json.loads((APP/'src/bundled-tools.json').read_text(encoding='utf-8'))['openmouse']
    folder = APP / 'resources/tools/openmouse'
    folder.mkdir(parents=True, exist_ok=True)
    if folder.resolve() != folder:
        raise ValueError('Unexpected OpenMouse destination.')
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)
        setup = stage / 'setup.exe'
        def fetch(url, digest, path):
            updates.download(dict(url=url, sha256=digest), path, lambda *_: None, threading.Event())

        openmouse_package.check_asset('v' + record['version'], record['url'])
        fetch(record['url'], record['archive_sha256'], setup)
        digest = openmouse_package.unpack(setup, stage, record['version'], threading.Event())
        if digest != record['sha256']:
            raise ValueError('Unexpected OpenMouse payload. Review the publisher build.')
        license_url = f"https://raw.githubusercontent.com/{record['repo']}/v{record['version']}/LICENSE"
        fetch(license_url, record['license_sha256'], stage / 'UPSTREAM-LICENSE.txt')
        (stage / 'UPSTREAM.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
        for name in ('UPSTREAM-LICENSE.txt', 'UPSTREAM.json', record['exe']):
            (stage / name).replace(folder / name)
    print('Verified OpenMouse Desktop', record['version'], 'and its licence.')


if __name__ == '__main__':
    bundle()

