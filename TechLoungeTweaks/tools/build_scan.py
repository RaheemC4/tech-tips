"""Compile and exercise the optional read-only x64 folder scanner."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1]


def check(internal):
    sys.path.insert(0, str(APP / 'src'))
    import cleanup
    with patch.object(sys, 'frozen', True, create=True), \
            patch.object(sys, '_MEIPASS', str(internal), create=True):
        native = cleanup._scanner()
    if native is None:
        raise RuntimeError('The packaged folder scanner could not be loaded.')
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / 'cache-💾'
        nested = root / 'nested-ß'
        nested.mkdir(parents=True)
        (nested / 'one').write_bytes(b'123')
        # More than one directory buffer, including empty files.
        for i in range(400):
            (root / str(i)).write_bytes(b'x' * (i % 2))
        outside = Path(folder) / 'outside'
        outside.mkdir()
        (outside / 'keep').write_bytes(b'private')
        link = root / 'junction'
        subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(outside)],
                       check=True, capture_output=True)
        try:
            with patch.object(cleanup, '_scanner', return_value=None):
                original = cleanup._dir_size(str(root))
            # Fail if native code silently hands this test back to Python.
            with patch.object(cleanup, '_scanner', return_value=native), \
                    patch.object(os, 'scandir', side_effect=AssertionError('Unexpected fallback')):
                measured = cleanup._dir_size(str(root))
            if measured != (203, 401) or measured != original or (outside / 'keep').read_bytes() != b'private':
                raise RuntimeError('Native scan differs from the expected files and bytes.')
        finally:
            link.rmdir()
    print('PASS: packaged Rust scanner matches Python on Unicode, multiple buffers and junctions.')


def build(destination):
    rust = shutil.which('rustc')
    if not rust:
        print('rustc unavailable. This build will use the Python directory scanner.')
        return
    work = APP / 'src/build/scan'
    work.mkdir(parents=True, exist_ok=True)
    dll = work / 'tlt_scan.dll'
    subprocess.run([rust, '--edition=2021', '--crate-type=cdylib', '--target=x86_64-pc-windows-msvc',
                    '-O', '-C', 'target-feature=+crt-static', '-C', 'strip=symbols',
                    str(APP / 'src/scan_tree.rs'), '-o', str(dll)], cwd=work, check=True)
    internal = destination / '_internal'
    shutil.copy2(dll, internal / dll.name)
    check(internal)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve(strict=True))
