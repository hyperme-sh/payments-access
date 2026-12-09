"""Verify public upstream text bindings against existing archives; never execute code."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import tarfile
import zipfile


def safe_file(root: Path, relative: str) -> bytes:
    path = PurePosixPath(relative)
    target = root / relative
    if path.is_absolute() or '..' in path.parts or '\\' in relative or target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):
        raise ValueError('unsafe upstream path')
    if not target.is_file() or target.stat().st_size > 2 * 1024 * 1024:
        raise ValueError('invalid upstream file')
    return target.read_bytes()


def verify(row: dict, archives: dict[str, Path], upstream: Path) -> None:
    for kind, artifact in row['artifacts'].items():
        path = archives[kind]
        if path.stat().st_size > 100 * 1024 * 1024:
            raise ValueError('archive budget exceeded')
        data = path.read_bytes()
        if len(data) != artifact['size'] or 'sha256:'+hashlib.sha256(data).hexdigest() != artifact['hash']:
            raise ValueError('archive differs from declared artifact')
        for anchor in [a for a in row['anchors'] if a['artifact_kind'] == kind]:
            member = anchor['member']
            pure = PurePosixPath(member)
            if pure.is_absolute() or '..' in pure.parts or '\\' in member:
                raise ValueError('unsafe archive member')
            if kind == 'wheel':
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    matches = [m for m in archive.infolist() if m.filename == member]
                    if len(matches) != 1 or matches[0].is_dir() or stat.S_ISLNK(matches[0].external_attr >> 16) or matches[0].file_size > 2 * 1024 * 1024:
                        raise ValueError('invalid wheel anchor')
                    content = archive.read(matches[0])
            elif kind == 'sdist':
                with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                    matches = [m for m in archive if m.name == member]
                    if len(matches) != 1 or not matches[0].isfile() or matches[0].size > 2 * 1024 * 1024:
                        raise ValueError('invalid source anchor')
                    content = archive.extractfile(matches[0]).read()
            else:
                raise ValueError('unknown artifact kind')
            original = safe_file(upstream, anchor['upstream_path'])
            if content != original or hashlib.sha256(content).hexdigest() != anchor['sha256']:
                raise ValueError('upstream anchor differs')
    if not row['anchors'] or {a['artifact_kind'] for a in row['anchors']} != set(row['artifacts']):
        raise ValueError('missing artifact anchor')
    for text in row['texts']:
        if hashlib.sha256(safe_file(upstream, text['upstream_path'])).hexdigest() != text['sha256']:
            raise ValueError('upstream legal text differs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'upstream', 'wheel', 'sdist'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--package', required=True)
    args = parser.parse_args()
    rows = [r for r in json.loads(args.manifest.read_text())['dependencies'] if r['name'] == args.package]
    if len(rows) != 1:
        raise ValueError('unique upstream package required')
    verify(rows[0], {'wheel': args.wheel, 'sdist': args.sdist}, args.upstream)
