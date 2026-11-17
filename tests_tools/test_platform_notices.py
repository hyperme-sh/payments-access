import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tomllib
import zipfile
import pytest

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
collector = load('collect_registry_notices')
snapshot = load('prepare_snapshot')


def test_collects_each_platform_without_installing_it(tmp_path):
    wheels = []
    for platform in ('linux_x86_64', 'win_amd64'):
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w') as archive:
            archive.writestr('pkg.dist-info/licenses/LICENSE', f'legal text {platform}')
            archive.writestr('pkg/native.so', b'do not load this')
        data = out.getvalue(); filename = f'pkg-1-cp313-cp313-{platform}.whl'
        (tmp_path/filename).write_bytes(data)
        wheels.append({'url': f'https://example.test/{filename}', 'size': len(data), 'hash': 'sha256:'+hashlib.sha256(data).hexdigest()})
    package = {'name': 'pkg', 'version': '1', 'source': {'registry': 'https://example.test'}, 'wheels': wheels}
    result = collector.collect_platform({'package': [package]}, 'pkg', tmp_path, tmp_path/'output')
    assert result['publication_allowed'] is False
    assert len(result['dependencies'][0]['artifacts']) == 2
    rows, files = snapshot.platform_attribution(tmp_path/'output', {'package': [package]})
    assert rows['pkg']['artifacts_with_legal_text'] == 2
    assert not any(name.endswith('.so') for name in files)
    with pytest.raises(ValueError, match='output'): collector.collect_platform({'package': [package]}, 'pkg', tmp_path, tmp_path/'output')


def test_all_locked_psycopg_wheels_retained_without_clearing_source(tmp_path):
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    rows, files = snapshot.platform_attribution(ROOT, lock)
    assert set(rows) == {'psycopg-binary', 'markupsafe', 'ckzg', 'watchdog', 'cffi', 'orjson', 'cbor2'}
    for name, count in [('markupsafe', 90), ('ckzg', 24), ('watchdog', 10), ('cffi', 62), ('orjson', 30), ('cbor2', 41)]:
        assert rows[name]['artifacts'] == count
        assert rows[name]['artifacts_with_legal_text'] == count
    assert rows['psycopg-binary']['artifacts'] == 33
    assert rows['psycopg-binary']['artifacts_with_legal_text'] == 33
    result = snapshot.prepare(ROOT, tmp_path/'prepared')
    for name, data in files.items(): assert (tmp_path/'prepared'/name).read_bytes() == data
    binary = next(row for row in result['dependencies'] if row['name'] == 'psycopg-binary')
    assert binary['license'] == 'unreviewed; redistribution blocked'
    assert 'unavailable' in binary['source_legal_status']
    assert binary['platform_legal_inventory']['artifacts'] == 33


@pytest.mark.parametrize('change', ['hash', 'version', 'missing', 'duplicate', 'text', 'path', 'member'])
def test_platform_inventory_refuses_drift(tmp_path, change):
    shutil.copytree(ROOT/'distribution', tmp_path/'distribution')
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    path = tmp_path/'distribution/platform-attribution.json'; report = json.loads(path.read_text()); row = report['dependencies'][0]; artifact = row['artifacts'][0]
    if change == 'hash': artifact['artifact']['hash'] = 'sha256:'+'0'*64
    elif change == 'version': row['version'] = 'changed'
    elif change == 'missing': row['artifacts'].pop()
    elif change == 'duplicate': row['artifacts'].append(artifact)
    elif change == 'text': (tmp_path/artifact['texts'][0]['retained']).write_text('changed')
    elif change == 'path': artifact['texts'][0]['retained'] = '../private'
    else: artifact['texts'][0]['source_path'] = '../private'
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError): snapshot.platform_attribution(tmp_path, lock)
