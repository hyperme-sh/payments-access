"""Retain legal texts from existing locked source archives without unpacking code."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import tomllib

NOTICE = re.compile(r"^(LICENSE|LICENCE|NOTICE|COPYING|COPYRIGHT)(?:[._-].*)?$", re.I)


def inspect_sdist(artifact: dict, data: bytes) -> dict[str, bytes]:
    if len(data) > 100 * 1024 * 1024 or len(data) != artifact["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != artifact["hash"]:
        raise ValueError("source archive differs from lock")
    texts, seen, total, expanded = {}, set(), 0, 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r|gz") as archive:
        for member_count, item in enumerate(archive, 1):
            expanded += item.size
            if member_count > 200000 or expanded > 512 * 1024 * 1024:
                raise ValueError("source archive budget exceeded")
            duplicate = item.name in seen
            seen.add(item.name)
            if "\\" in item.name:
                raise ValueError("unsafe source legal member")
            path = PurePosixPath(item.name)
            if item.isdir() or not NOTICE.fullmatch(path.name):
                if duplicate:
                    raise ValueError("duplicate source member")
                continue
            if not item.isfile() or path.is_absolute() or ".." in path.parts or "\\" in item.name:
                raise ValueError("unsafe source legal member")
            total += item.size
            if item.size > 2 * 1024 * 1024 or total > 64 * 1024 * 1024:
                raise ValueError("legal text budget exceeded")
            content = archive.extractfile(item).read()
            if duplicate and texts.get(item.name) != content:
                raise ValueError("conflicting source legal member")
            if content.strip():
                texts[item.name] = content
    return texts


def selected(lock: dict, wheel_report: dict) -> list[dict]:
    missing = {row["name"] for row in wheel_report["dependencies"] if not row["texts"]}
    return [p for p in lock["package"] if "registry" in p.get("source", {}) and
            (p["name"] in missing or not any(w["url"].endswith("-none-any.whl") for w in p.get("wheels", [])))]


def collect(lock: dict, wheel_report: dict, archives: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("output must not exist")
    files, rows = {}, []
    for package in selected(lock, wheel_report):
        artifact = package.get("sdist")
        texts = inspect_sdist(artifact, (archives / artifact["url"].rsplit("/", 1)[-1]).read_bytes()) if artifact else {}
        row = {"name": package["name"], "version": package["version"], "source": package["source"], "artifact": artifact, "texts": [],
               "status": "locked source legal texts retained; binary and complete obligations unreviewed" if texts else
               "locked source legal text unavailable; redistribution unresolved"}
        for member, content in sorted(texts.items()):
            target = PurePosixPath("distribution/source-licenses") / package["name"] / member
            if target.is_absolute() or ".." in target.parts or "\\" in str(target):
                raise ValueError("unsafe package path")
            files[str(target)] = content
            row["texts"].append({"source_path": member, "retained": str(target), "sha256": hashlib.sha256(content).hexdigest()})
        rows.append(row)
    report = {"schema_version": 1, "publication_allowed": False,
              "scope": "Locked source archives for packages without a universal wheel or without legal text in that wheel. Source texts do not clear binary, inline, bundled or replacement obligations.",
              "dependencies": sorted(rows, key=lambda row: row["name"])}
    files["distribution/source-attribution.json"] = (json.dumps(report, indent=2) + "\n").encode()
    for name, content in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("lock", "wheel_report", "archives", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    collect(tomllib.loads(args.lock.read_text()), json.loads(args.wheel_report.read_text()), args.archives, args.output)
