import hashlib
import importlib.util
from pathlib import Path
import subprocess
import pytest

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module
verifier = load('verify_git_legal_binding')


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
