import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tomllib
import pytest

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
verifier = load('verify_git_legal_binding')
snapshot = load('prepare_snapshot')


def fixture_repo(tmp_path):
    repo = tmp_path/'repo'; repo.mkdir()
    def git(*args): return subprocess.check_output(['git','-c','core.hooksPath=/dev/null','-c','commit.gpgsign=false','-C',str(repo),*args]).decode().strip()
    git('init','-q'); git('config','user.name','Attribution Test'); git('config','user.email','attribution@example.invalid')
    (repo/'package/src').mkdir(parents=True); source = b'value = 1\n'; (repo/'package/src/module.py').write_bytes(source)
    git('add','.'); git('commit','-qm','pinned source'); old = git('rev-parse','HEAD')
    legal = b'Original package legal text\n'; (repo/'package/LICENSE').write_bytes(legal); (repo/'package/README').write_text('packaging changed')
    git('add','.'); git('commit','-qm','licensed source'); new = git('rev-parse','HEAD')
    row = {'pinned_revision':old,'licensed_revision':new,'runtime_path':'package/src','runtime_tree':git('rev-parse',old+':package/src'),
           'runtime_files':[{'path':'package/src/module.py','git_blob':git('rev-parse',old+':package/src/module.py'),'mode':'100644','sha256':hashlib.sha256(source).hexdigest()}],
           'texts':[{'source_path':'package/LICENSE','sha256':hashlib.sha256(legal).hexdigest()}]}
    return repo, row, git


def test_matches_full_runtime_tree_despite_explicit_packaging_difference(tmp_path):
    repo, row, _ = fixture_repo(tmp_path); verifier.verify(repo, row)


@pytest.mark.parametrize('change',['runtime','legal','missing','revision'])
def test_git_binding_refuses_drift(tmp_path, change):
    repo, row, git = fixture_repo(tmp_path)
    if change == 'runtime':
        (repo/'package/src/module.py').write_text('value = 2\n'); git('add','.'); git('commit','-qm','changed runtime'); row['licensed_revision'] = git('rev-parse','HEAD')
    elif change == 'legal': row['texts'][0]['sha256'] = '0'*64
    elif change == 'missing': row['runtime_files'] = []
    else: row['licensed_revision'] = 'main'
    with pytest.raises(ValueError): verifier.verify(repo, row)


def test_retains_matching_runtime_texts_without_rewriting_pinned_license_status(tmp_path):
    lock = tomllib.loads((ROOT/'uv.lock').read_text()); rows, files = snapshot.matching_source_attribution(ROOT, lock)
    assert set(rows) == {'operator-ban-store'}
    result = snapshot.prepare(ROOT, tmp_path/'prepared')
    for name, data in files.items(): assert (tmp_path/'prepared'/name).read_bytes() == data
    row = next(p for p in result['dependencies'] if p['name']=='operator-ban-store')
    assert row['license'].startswith('no legal text at pinned revision')
    assert row['matching_runtime_legal_status'].startswith('matching runtime-only upstream legal texts retained')
    assert result['publication'] == 'not authorized'


@pytest.mark.parametrize('change',['pin','revision','tree','missing','text','path','duplicate'])
def test_matching_source_inventory_refuses_drift(tmp_path, change):
    shutil.copytree(ROOT/'distribution',tmp_path/'distribution'); lock = tomllib.loads((ROOT/'uv.lock').read_text())
    path = tmp_path/'distribution/matching-source-attribution.json'; report = json.loads(path.read_text()); row = report['dependencies'][0]
    if change == 'pin': row['pinned_revision']='0'*40
    elif change == 'revision': row['licensed_revision']='main'
    elif change == 'tree': row['runtime_tree']='invalid'
    elif change == 'missing': row['runtime_files']=[]
    elif change == 'text': (tmp_path/row['texts'][0]['retained']).write_text('changed')
    elif change == 'path': row['texts'][0]['retained']='../private'
    else: report['dependencies'].append(row)
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError): snapshot.matching_source_attribution(tmp_path,lock)
