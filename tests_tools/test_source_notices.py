import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tarfile
import tomllib
import pytest

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module
collector = load('collect_source_notices')
snapshot = load('prepare_snapshot')


def archive(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as tar:
        for name, data in files:
            info = tarfile.TarInfo(name) if isinstance(name, str) else name
            info.size = len(data); tar.addfile(info, io.BytesIO(data))
    data = out.getvalue()
    return {'url': 'https://example.test/pkg.tar.gz', 'hash': 'sha256:'+hashlib.sha256(data).hexdigest(), 'size': len(data)}, data


def test_original_text_retention_and_identical_duplicate():
    artifact, data = archive([('pkg/LICENSE', b'original'), ('pkg/code.py', b'raise RuntimeError()'), ('pkg/LICENSE', b'original')])
    assert collector.inspect_sdist(artifact, data) == {'pkg/LICENSE': b'original'}
    with pytest.raises(ValueError, match='lock'): collector.inspect_sdist(artifact, data+b'changed')


@pytest.mark.parametrize('name', ['../LICENSE', '/LICENSE', r'pkg\LICENSE'])
def test_unsafe_paths(name):
    artifact, data = archive([(name, b'text')])
    with pytest.raises(ValueError, match='unsafe'): collector.inspect_sdist(artifact, data)


def test_conflicting_duplicates_and_links():
    artifact, data = archive([('pkg/LICENSE', b'first'), ('pkg/LICENSE', b'second')])
    with pytest.raises(ValueError, match='conflicting'): collector.inspect_sdist(artifact, data)
    for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
        info = tarfile.TarInfo('pkg/LICENSE'); info.type = kind; info.linkname = '../private'
        artifact, data = archive([(info, b'')])
        with pytest.raises(ValueError, match='unsafe'): collector.inspect_sdist(artifact, data)


def test_source_inventory_does_not_clear_binary_or_missing_archive(tmp_path):
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    wheels, _ = snapshot.registry_attribution(ROOT, lock)
    rows, files = snapshot.source_attribution(ROOT, lock, wheels)
    assert len(rows) == 34
    assert sum(bool(row['texts']) for row in rows.values()) == 32
    assert rows['psycopg-binary']['artifact'] is None
    assert rows['streamlit']['texts'] == []
    result = snapshot.prepare(ROOT, tmp_path/'prepared')
    for name, data in files.items(): assert (tmp_path/'prepared'/name).read_bytes() == data
    native = next(row for row in result['dependencies'] if row['name'] == 'numpy')
    assert native['license'] == 'unreviewed; redistribution blocked'
    assert native['source_legal_status'].startswith('locked source legal texts retained')
    assert result['publication'] == 'not authorized'


@pytest.mark.parametrize('change', ['hash', 'version', 'missing', 'duplicate', 'text', 'path', 'status'])
def test_source_inventory_refuses_drift(tmp_path, change):
    shutil.copytree(ROOT/'distribution', tmp_path/'distribution')
    lock = tomllib.loads((ROOT/'uv.lock').read_text()); wheels, _ = snapshot.registry_attribution(tmp_path, lock)
    path = tmp_path/'distribution/source-attribution.json'; report = json.loads(path.read_text()); row = report['dependencies'][0]
    if change == 'hash': row['artifact']['hash'] = 'sha256:'+'0'*64
    elif change == 'version': row['version'] = 'changed'
    elif change == 'missing': report['dependencies'].pop()
    elif change == 'duplicate': report['dependencies'].append(row)
    elif change == 'text': (tmp_path/row['texts'][0]['retained']).write_text('changed')
    elif change == 'path': row['texts'][0]['retained'] = '../private'
    else: row['status'] = 'cleared'
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError): snapshot.source_attribution(tmp_path, lock, wheels)
