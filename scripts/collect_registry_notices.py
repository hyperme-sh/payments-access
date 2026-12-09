"""Inspect locked wheel bytes offline; never install or execute package contents."""
from __future__ import annotations
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

NOTICE = re.compile(r"^(LICENSE|LICENCE|NOTICE|COPYING|COPYRIGHT)(?:[._-].*)?$", re.I)


def inspect_wheel(artifact: dict, data: bytes) -> dict[str, bytes]:
    if len(data) > 100 * 1024 * 1024 or len(data) != artifact["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != artifact["hash"]:
        raise ValueError("wheel bytes differ from lock")
    texts, total = {}, 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = [item.filename for item in archive.infolist()]
        if len(names) != len(set(names)):
            raise ValueError("duplicate wheel members")
        for item in archive.infolist():
            if "\\" in item.filename:
                raise ValueError("unsafe legal member")
            path = PurePosixPath(item.filename)
            if item.is_dir() or not NOTICE.fullmatch(path.name):
                continue
            if path.is_absolute() or ".." in path.parts or "\\" in item.filename or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError("unsafe legal member")
            total += item.file_size
            if item.file_size > 2 * 1024 * 1024 or total > 64 * 1024 * 1024:
                raise ValueError("legal member budget exceeded")
            content = archive.read(item)
            if content.strip():
                texts[item.filename] = content
    return texts


def local_wheel(directory, artifact: dict) -> Path:
    filename = artifact["url"].rsplit("/", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+[.]whl", filename):
        raise ValueError("invalid wheel filename")
    root = Path(directory).resolve(strict=True)
    path = root / filename
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular wheel file")
    return path


def collect(lock: dict, wheel_directory, output) -> dict:
    import json
    output = Path(output)
    if output.exists():
        raise ValueError("output must not exist")
    rows, files = [], {}
    for package in lock["package"]:
        if "registry" not in package.get("source", {}):
            continue
        wheels = [w for w in package.get("wheels", []) if w["url"].endswith("-none-any.whl")]
        if len(wheels) > 1:
            raise ValueError("ambiguous universal wheel")
        for artifact in wheels:
            data = local_wheel(wheel_directory, artifact).read_bytes()
            texts = inspect_wheel(artifact, data)
            row = {"name": package["name"], "version": package["version"], "source": package["source"],
                   "artifact": artifact, "texts": [], "status":
                   "selected locked wheel legal texts retained; bundled and transitive obligations unreviewed" if texts else
                   "selected locked wheel has no legal text; redistribution unresolved"}
            for member, content in sorted(texts.items()):
                target = PurePosixPath("distribution/registry-licenses") / package["name"] / member
                if target.is_absolute() or ".." in target.parts or "\\" in str(target):
                    raise ValueError("unsafe package path")
                files[str(target)] = content
                row["texts"].append({"source_path": member, "retained": str(target), "sha256": hashlib.sha256(content).hexdigest()})
            rows.append(row)
    report = {"schema_version": 1, "publication_allowed": False,
              "scope": "All locked universal wheels only; platform-specific artifacts, inline copyright and bundled/transitive obligations remain unreviewed. Retained texts do not establish redistribution clearance.",
              "dependencies": sorted(rows, key=lambda row: row["name"])}
    files["distribution/registry-attribution.json"] = (json.dumps(report, indent=2) + "\n").encode()
    output.mkdir(parents=True)
    for name, content in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return report


def collect_platform(lock: dict, package_name: str, wheel_directory, output) -> dict:
    import json
    output = Path(output)
    if output.exists():
        raise ValueError("output must not exist")
    matches = [p for p in lock["package"] if p["name"] == package_name and "registry" in p.get("source", {})]
    if len(matches) != 1 or not matches[0].get("wheels"):
        raise ValueError("exact registry package with wheels required")
    package = matches[0]
    artifacts, files = [], {}
    for artifact in package["wheels"]:
        filename = artifact["url"].rsplit("/", 1)[-1]
        texts = inspect_wheel(artifact, local_wheel(wheel_directory, artifact).read_bytes())
        row = {"artifact": artifact, "texts": []}
        for member, content in sorted(texts.items()):
            target = PurePosixPath("distribution/platform-licenses") / package_name / filename.removesuffix(".whl") / member
            if target.is_absolute() or ".." in target.parts or "\\" in str(target):
                raise ValueError("unsafe package path")
            files[str(target)] = content
            row["texts"].append({"source_path": member, "retained": str(target), "sha256": hashlib.sha256(content).hexdigest()})
        artifacts.append(row)
    report = {"schema_version": 1, "publication_allowed": False,
              "scope": "All locked wheels for the selected package only. Original legal files retained; native source/replacement and complete bundled/inline attribution remain unreviewed. No build or deployment qualification.",
              "dependencies": [{"name": package_name, "version": package["version"], "source": package["source"], "artifacts": artifacts}]}
    files["distribution/platform-attribution.json"] = (json.dumps(report, indent=2) + "\n").encode()
    output.mkdir(parents=True)
    for name, content in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return report


if __name__ == "__main__":
    import argparse
    import tomllib
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform-package")
    parser.add_argument("lock", type=Path)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    lock = tomllib.loads(args.lock.read_text())
    if args.platform_package:
        collect_platform(lock, args.platform_package, args.wheels, args.output)
    else:
        collect(lock, args.wheels, args.output)
