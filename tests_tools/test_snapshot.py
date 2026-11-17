import importlib.util
from pathlib import Path
import shutil
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_snapshot", ROOT / "scripts/prepare_snapshot.py")
snapshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snapshot)


def test_snapshot_excludes_private_material_and_preserves_runtime(tmp_path):
    target = tmp_path / "snapshot"
    result = snapshot.prepare(ROOT, target)
    assert not any(target.rglob("*.whl"))
    assert not (target / "tests_artifacts").exists()
    assert not (target / ".github").exists()
    assert not (target / "releases").exists()
    assert (target / "CONTRIBUTING.md").is_file()
    assert result["owner_license"].startswith("Apache-2.0")
    for name in ("LICENSE", "NOTICE"):
        assert (target/name).read_bytes() == (ROOT/name).read_bytes()
    assert "unresolved" in result["required_notices"]
    for path in (ROOT / "src").rglob("*.py"):
        assert (target / path.relative_to(ROOT)).read_bytes() == path.read_bytes()


@pytest.mark.parametrize("content", [
    b"-----BEGIN PRIVATE KEY-----", b"ghp_" + b"x" * 36,
    b"postgresql://owner:secret@database/db",
])
def test_rejects_credential_patterns(content):
    with pytest.raises(ValueError, match="credential-shaped"):
        snapshot.scan("sample.py", content)


def test_rejects_unreviewed_source_and_symlinks(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(ROOT / name, root / name)
    shutil.copytree(ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    unwanted = root / "src/private.whl"
    unwanted.write_bytes(b"private")
    with pytest.raises(ValueError, match="unreviewed"):
        snapshot.prepare(root, tmp_path / "output")
    unwanted.unlink()
    (root / "src/link.py").symlink_to(ROOT / "pyproject.toml")
    with pytest.raises(ValueError, match="symlinks"):
        snapshot.prepare(root, tmp_path / "output")


def test_built_archive_cannot_add_private_files(tmp_path):
    import io
    import tarfile
    import zipfile
    source = tmp_path / "source"
    source.mkdir()
    (source / "public.py").write_text("value = 1\n")
    dist = tmp_path / "dist"
    dist.mkdir()
    with zipfile.ZipFile(dist / "sample.whl", "w") as archive:
        archive.writestr("public.py", "value = 1\n")
    def build(extra):
        with tarfile.open(dist / "sample.tar.gz", "w:gz") as archive:
            for name, content in {"public.py": b"value = 1\n", **extra}.items():
                member = tarfile.TarInfo("sample/" + name)
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
    build({})
    snapshot.verify_artifacts(source, dist)
    build({"private.whl": b"not allowed"})
    with pytest.raises(ValueError, match="differs"):
        snapshot.verify_artifacts(source, dist)


def test_snapshot_refuses_missing_or_changed_wheel_license(tmp_path):
    import io
    import tarfile
    import zipfile
    source = tmp_path / "source"; source.mkdir()
    dist = tmp_path / "dist"; dist.mkdir()
    for name in ("LICENSE", "NOTICE"):
        (source/name).write_bytes((ROOT/name).read_bytes())
    with tarfile.open(dist/"sample.tar.gz", "w:gz") as archive:
        for name in ("LICENSE", "NOTICE"):
            data=(source/name).read_bytes()
            item=tarfile.TarInfo("sample/"+name);item.size=len(data)
            archive.addfile(item,io.BytesIO(data))
    for mode in ("valid", "missing", "changed"):
        with zipfile.ZipFile(dist/"sample.whl", "w") as archive:
            for name in ("LICENSE", "NOTICE"):
                if mode == "missing" and name == "NOTICE":continue
                data=b"changed" if mode == "changed" and name == "LICENSE" else (source/name).read_bytes()
                archive.writestr("sample.dist-info/licenses/"+name,data)
        if mode == "valid":snapshot.verify_artifacts(source,dist)
        else:
            with pytest.raises(ValueError,match="wheel owner legal"):
                snapshot.verify_artifacts(source,dist)


def test_pinned_dependency_attribution_is_retained(tmp_path):
    import tomllib
    rows, files = snapshot.dependency_attribution(ROOT, tomllib.loads((ROOT/'uv.lock').read_text()))
    assert len(rows) == 8
    assert len([r for r in rows.values() if r['texts']]) == 7
    assert rows['operator-ban-store']['texts'] == []
    result = snapshot.prepare(ROOT, tmp_path/'snapshot')
    assert result['publication'] == 'not authorized'
    for name, data in files.items():
        assert (tmp_path/'snapshot'/name).read_bytes() == data


@pytest.mark.parametrize('mutation', ['revision', 'lock', 'text', 'escape', 'missing'])
def test_attribution_rejects_drift(tmp_path, mutation):
    import json
    import tomllib
    shutil.copytree(ROOT/'distribution', tmp_path/'distribution')
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    path = tmp_path/'distribution/dependency-attribution.json'
    report = json.loads(path.read_text())
    row = report['dependencies'][0]
    if mutation == 'revision': row['revision'] = '0'*40
    elif mutation == 'lock': row['source']['git'] += 'changed'
    elif mutation == 'text': (tmp_path/row['texts'][0]['retained']).write_text('changed')
    elif mutation == 'escape': row['texts'][0]['retained'] = '../outside'
    else: report['dependencies'].pop()
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError): snapshot.dependency_attribution(tmp_path, lock)


def test_registry_notices_are_retained_without_clearing_other_dependencies(tmp_path):
    import tomllib
    rows, files = snapshot.registry_attribution(ROOT, tomllib.loads((ROOT/'uv.lock').read_text()))
    assert len(rows) == 151
    assert sum(bool(row['texts']) for row in rows.values()) == 150
    assert rows['streamlit']['texts'] == []
    assert 'unresolved' in rows['streamlit']['status']
    result = snapshot.prepare(ROOT, tmp_path/'snapshot')
    for name, data in files.items():
        assert (tmp_path/'snapshot'/name).read_bytes() == data
    binary = next(r for r in result['dependencies'] if r['name'] == 'psycopg-binary')
    assert binary['license'] == 'unreviewed; redistribution blocked'
    assert result['publication'] == 'not authorized'


@pytest.mark.parametrize('mutation', ['version', 'artifact', 'duplicate', 'empty', 'bytes', 'escape', 'source', 'missing'])
def test_registry_notices_reject_drift(tmp_path, mutation):
    import json
    import tomllib
    shutil.copytree(ROOT/'distribution', tmp_path/'distribution')
    lock = tomllib.loads((ROOT/'uv.lock').read_text())
    path = tmp_path/'distribution/registry-attribution.json'
    report = json.loads(path.read_text()); row = report['dependencies'][0]
    if mutation == 'version': row['version'] = '0.0.0'
    elif mutation == 'artifact': row['artifact']['hash'] = 'sha256:'+'0'*64
    elif mutation == 'duplicate': report['dependencies'].append(row)
    elif mutation == 'empty': row['texts'] = []
    elif mutation == 'bytes': (tmp_path/row['texts'][0]['retained']).write_text('changed')
    elif mutation == 'escape': row['texts'][0]['retained'] = '../outside'
    elif mutation == 'source': row['texts'][0]['source_path'] = '../outside'
    else: report['dependencies'].pop()
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError): snapshot.registry_attribution(tmp_path, lock)
