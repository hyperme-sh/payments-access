"""Verify runtime-tree equality and original legal bytes using existing Git objects."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(['git', '-C', str(repo), *args])


def safe_path(value: str) -> str:
    p = PurePosixPath(value)
    if not value or p.is_absolute() or '..' in p.parts or '\\' in value:
        raise ValueError('unsafe source path')
    return value


def verify(repo: Path, row: dict) -> None:
    revisions = (row['pinned_revision'], row['licensed_revision'])
    if any(not re.fullmatch(r'[a-f0-9]{40}', r) for r in revisions):
        raise ValueError('immutable revisions required')
    runtime = safe_path(row['runtime_path'])
    expected = {f['path']: f for f in row['runtime_files']}
    if not expected or len(expected) != len(row['runtime_files']):
        raise ValueError('invalid runtime inventory')
    for revision in revisions:
        tree = git(repo, 'rev-parse', revision+':'+runtime).decode().strip()
        if tree != row['runtime_tree']:
            raise ValueError('runtime tree differs')
        files = {}
        for entry in git(repo, 'ls-tree', '-r', '-z', revision, '--', runtime+'/').split(b'\0'):
            if not entry: continue
            info, name = entry.split(b'\t', 1); mode, kind, blob = info.decode().split(); path = name.decode()
            if kind != 'blob' or mode not in ('100644', '100755'):
                raise ValueError('non-regular runtime source')
            content = git(repo, 'cat-file', 'blob', blob)
            files[path] = {'path': path, 'git_blob': blob, 'mode': mode, 'sha256': hashlib.sha256(content).hexdigest()}
        if files != expected:
            raise ValueError('runtime source inventory differs')
    if not row['texts']:
        raise ValueError('legal texts missing')
    for text in row['texts']:
        path = safe_path(text['source_path'])
        content = git(repo, 'cat-file', 'blob', row['licensed_revision']+':'+path)
        if hashlib.sha256(content).hexdigest() != text['sha256']:
            raise ValueError('licensed source legal text differs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path); parser.add_argument('repository', type=Path)
    parser.add_argument('--package', required=True)
    args = parser.parse_args()
    rows = [r for r in json.loads(args.manifest.read_text())['dependencies'] if r['name'] == args.package]
    if len(rows) != 1: raise ValueError('unique source supplement required')
    verify(args.repository, rows[0])
