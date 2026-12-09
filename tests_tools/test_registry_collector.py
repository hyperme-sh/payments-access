import hashlib
import importlib.util
import io
from pathlib import Path
import stat
import zipfile
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('registry_collector', ROOT/'scripts/collect_registry_notices.py')
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def archive(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as wheel:
        for name, data in files:
            wheel.writestr(name, data)
    data = output.getvalue()
    return {'url': 'https://example.test/pkg-1-py3-none-any.whl', 'hash': 'sha256:'+hashlib.sha256(data).hexdigest(), 'size': len(data)}, data


def test_extracts_original_text_without_executing_package(tmp_path):
    artifact, data = archive([('pkg/__init__.py', 'raise RuntimeError("must not execute")'), ('pkg.dist-info/licenses/LICENSE', b'Original legal text\n'), ('pkg/nested/NOTICE.txt', b'Nested notice\n')])
    assert collector.inspect_wheel(artifact, data) == {'pkg.dist-info/licenses/LICENSE': b'Original legal text\n', 'pkg/nested/NOTICE.txt': b'Nested notice\n'}
    (tmp_path/'pkg-1-py3-none-any.whl').write_bytes(data)
    lock = {'package': [{'name': 'pkg', 'version': '1', 'source': {'registry': 'https://example.test'}, 'wheels': [artifact]}]}
    report = collector.collect(lock, tmp_path, tmp_path/'output')
    assert report['publication_allowed'] is False
    for row in report['dependencies'][0]['texts']:
        assert hashlib.sha256((tmp_path/'output'/row['retained']).read_bytes()).hexdigest() == row['sha256']
    with pytest.raises(ValueError, match='output'): collector.collect(lock, tmp_path, tmp_path/'output')


def test_refuses_wrong_archive_bytes():
    artifact, data = archive([('LICENSE', b'text')])
    with pytest.raises(ValueError, match='lock'): collector.inspect_wheel(artifact, data+b'changed')


@pytest.mark.parametrize('member', ['../LICENSE', '/LICENSE', r'folder\LICENSE'])
def test_refuses_escaping_legal_members(member):
    artifact, data = archive([(member, b'text')])
    with pytest.raises(ValueError, match='unsafe'): collector.inspect_wheel(artifact, data)


def test_refuses_legal_links_and_oversized_texts():
    info = zipfile.ZipInfo('LICENSE'); info.create_system = 3; info.external_attr = (stat.S_IFLNK | 0o777) << 16
    for files, expected in [([(info, b'elsewhere')], 'unsafe'), ([('LICENSE', b'x'*(2*1024*1024+1))], 'budget')]:
        artifact, data = archive(files)
        with pytest.raises(ValueError, match=expected): collector.inspect_wheel(artifact, data)


def test_missing_text_is_explicit(tmp_path):
    artifact, data = archive([('pkg/__init__.py', b'')]); (tmp_path/'pkg-1-py3-none-any.whl').write_bytes(data)
    lock = {'package': [{'name': 'pkg', 'version': '1', 'source': {'registry': 'https://example.test'}, 'wheels': [artifact]}]}
    report = collector.collect(lock, tmp_path, tmp_path/'output')
    assert report['dependencies'][0]['texts'] == []
    assert 'unresolved' in report['dependencies'][0]['status']


def test_duplicate_members_are_rejected():
    with pytest.warns(UserWarning, match='Duplicate name'):
        artifact, data = archive([('LICENSE', b'first'), ('LICENSE', b'second')])
    with pytest.raises(ValueError, match='duplicate'): collector.inspect_wheel(artifact, data)


def test_local_wheel_requires_a_regular_file(tmp_path):
    artifact, data = archive([('LICENSE', b'text')])
    source = tmp_path / 'source'
    source.write_bytes(data)
    (tmp_path / artifact['url'].rsplit('/', 1)[-1]).symlink_to(source)
    with pytest.raises(ValueError, match='regular wheel'):
        collector.local_wheel(tmp_path, artifact)
