import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import zipfile
import pytest

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
verifier = load('verify_upstream_notices')


def bound_fixture(tmp_path):
    upstream = tmp_path/'upstream'; upstream.mkdir()
    source = b'raise RuntimeError("must not execute")\n'
    legal = b'Original upstream legal text\n'
    (upstream/'module.py').write_bytes(source); (upstream/'LICENSE').write_bytes(legal)
    wheel = tmp_path/'pkg.whl'
    with zipfile.ZipFile(wheel, 'w') as archive: archive.writestr('pkg/module.py', source)
    sdist = tmp_path/'pkg.tar.gz'
    with tarfile.open(sdist, 'w:gz') as archive:
        info = tarfile.TarInfo('pkg-1/module.py'); info.size = len(source); archive.addfile(info, io.BytesIO(source))
    paths = {'wheel': wheel, 'sdist': sdist}
    artifacts = {kind: {'size': path.stat().st_size, 'hash': 'sha256:'+hashlib.sha256(path.read_bytes()).hexdigest()} for kind, path in paths.items()}
    row = {'artifacts': artifacts, 'anchors': [{'artifact_kind': kind, 'member': member, 'upstream_path': 'module.py', 'sha256': hashlib.sha256(source).hexdigest()} for kind, member in [('wheel','pkg/module.py'),('sdist','pkg-1/module.py')]], 'texts': [{'upstream_path': 'LICENSE', 'sha256': hashlib.sha256(legal).hexdigest()}]}
    return row, paths, upstream


def test_verifies_both_archive_bindings_without_execution(tmp_path):
    row, paths, upstream = bound_fixture(tmp_path)
    verifier.verify(row, paths, upstream)


@pytest.mark.parametrize('change', ['archive', 'source', 'legal', 'missing', 'hash', 'path'])
def test_binding_refuses_changes(tmp_path, change):
    row, paths, upstream = bound_fixture(tmp_path)
    if change == 'archive': paths['wheel'].write_bytes(paths['wheel'].read_bytes()+b'changed')
    elif change == 'source': (upstream/'module.py').write_bytes(b'changed')
    elif change == 'legal': (upstream/'LICENSE').write_bytes(b'changed')
    elif change == 'missing': row['anchors'].pop()
    elif change == 'hash': row['anchors'][0]['sha256'] = '0'*64
    else: row['anchors'][0]['upstream_path'] = '../private'
    with pytest.raises(ValueError): verifier.verify(row, paths, upstream)
