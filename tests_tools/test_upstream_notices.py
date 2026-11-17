import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tarfile
import tomllib
import zipfile
import pytest

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
verifier = load('verify_upstream_notices')
snapshot = load('prepare_snapshot')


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


def test_streamlit_original_license_retained_without_changing_archive_results(tmp_path):
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    rows, files = snapshot.upstream_attribution(ROOT, lock)
    assert set(rows) == {'streamlit'}
    report = json.loads((ROOT/'distribution/upstream-attribution.json').read_text())
    row = report['dependencies'][0]
    assert row['revision'] == 'ca6718b7d3d788c31c97d1bc9144fd8388168f57'
    assert len(row['anchors']) == 6
    result = snapshot.prepare(ROOT, tmp_path/'prepared')
    for name, data in files.items(): assert (tmp_path/'prepared'/name).read_bytes() == data
    package = next(p for p in result['dependencies'] if p['name'] == 'streamlit')
    assert 'no legal text' in package['license']
    assert 'unavailable' in package['source_legal_status']
    assert package['upstream_legal_status'].startswith('version-bound upstream legal text retained')
    assert result['publication'] == 'not authorized'


@pytest.mark.parametrize('change', ['artifact', 'version', 'revision', 'anchors', 'text', 'path', 'duplicate'])
def test_upstream_inventory_refuses_drift(tmp_path, change):
    shutil.copytree(ROOT/'distribution', tmp_path/'distribution')
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    path = tmp_path/'distribution/upstream-attribution.json'; report = json.loads(path.read_text()); row = report['dependencies'][0]
    if change == 'artifact': row['artifacts']['wheel']['hash'] = 'sha256:'+'0'*64
    elif change == 'version': row['version'] = 'changed'
    elif change == 'revision': row['revision'] = 'main'
    elif change == 'anchors': row['anchors'] = []
    elif change == 'text': (tmp_path/row['texts'][0]['retained']).write_text('changed')
    elif change == 'path': row['texts'][0]['retained'] = '../private'
    else: report['dependencies'].append(copy.deepcopy(row))
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError): snapshot.upstream_attribution(tmp_path, lock)
