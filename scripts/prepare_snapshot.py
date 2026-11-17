"""Prepare a bounded, unpublished source tree without bundled dependencies."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import tomllib
import tarfile
import zipfile

SECRET_PATTERNS = (
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    rb"gh[pousr]_[A-Za-z0-9]{30,}",
    rb"github_pat_[A-Za-z0-9_]{30,}",
    rb"AccountKey=[A-Za-z0-9+/]{40,}={0,2}",
    rb"(?:postgres(?:ql)?|https?)://[^\s/:]+:[^\s/@]+@",
)


def scan(name: str, data: bytes) -> None:
    if any(re.search(pattern, data) for pattern in SECRET_PATTERNS):
        raise ValueError(f"credential-shaped content in {name}")


def dependency_attribution(root: Path, lock: dict) -> tuple[dict, dict]:
    manifest_path = "distribution/dependency-attribution.json"
    raw = (root / manifest_path).read_bytes()
    report = json.loads(raw)
    if report.get("schema_version") != 1 or report.get("publication_allowed") is not False:
        raise ValueError("invalid dependency attribution boundary")
    expected = {p["name"]: p for p in lock["package"] if "git" in p.get("source", {})}
    rows = report["dependencies"]
    if len(rows) != len(expected) or {r["name"] for r in rows} != set(expected):
        raise ValueError("dependency attribution coverage differs from lock")
    files = {manifest_path: raw}
    for row in rows:
        item = expected[row["name"]]
        if row["source"] != item["source"] or row["version"] != item["version"]:
            raise ValueError("dependency attribution differs from lock")
        if row["revision"] != item["source"]["git"].rsplit("#", 1)[-1]:
            raise ValueError("dependency attribution revision differs")
        for text in row["texts"]:
            relative = Path(text["retained"])
            target = root / relative
            boundary = (root / "distribution/dependency-licenses").resolve()
            if relative.is_absolute() or ".." in relative.parts or target.is_symlink() or not target.resolve().is_relative_to(boundary):
                raise ValueError("dependency legal path escapes boundary")
            data = target.read_bytes()
            if not data.strip() or hashlib.sha256(data).hexdigest() != text["sha256"]:
                raise ValueError("dependency legal text differs")
            files[relative.as_posix()] = data
    return {r["name"]: r for r in rows}, files


def registry_attribution(root: Path, lock: dict) -> tuple[dict, dict]:
    manifest_path = "distribution/registry-attribution.json"
    raw = (root / manifest_path).read_bytes()
    report = json.loads(raw)
    if report.get("schema_version") != 1 or report.get("publication_allowed") is not False:
        raise ValueError("invalid registry attribution boundary")
    expected = {p["name"]: p for p in lock["package"] if "registry" in p.get("source", {})}
    rows, files = {}, {manifest_path: raw}
    for row in report["dependencies"]:
        name = row["name"]
        if name in rows or name not in expected:
            raise ValueError("duplicate or unknown registry attribution")
        item = expected[name]
        if row["version"] != item["version"] or row["source"] != item["source"] or row["artifact"] not in item.get("wheels", []) or not row["artifact"]["url"].endswith("-none-any.whl"):
            raise ValueError("registry artifact differs from lock")
        status = ("selected locked wheel legal texts retained; bundled and transitive obligations unreviewed" if row["texts"] else
                  "selected locked wheel has no legal text; redistribution unresolved")
        if row["status"] != status:
            raise ValueError("registry attribution status differs")
        for text in row["texts"]:
            relative = Path(text["retained"])
            target = root / relative
            boundary = (root / "distribution/registry-licenses" / name).resolve()
            if relative.is_absolute() or ".." in relative.parts or target.is_symlink() or not target.resolve().is_relative_to(boundary):
                raise ValueError("registry legal path escapes boundary")
            source_path = Path(text["source_path"])
            if source_path.is_absolute() or ".." in source_path.parts or relative != Path("distribution/registry-licenses") / name / source_path:
                raise ValueError("registry source path differs")
            data = target.read_bytes()
            if not data.strip() or hashlib.sha256(data).hexdigest() != text["sha256"]:
                raise ValueError("registry legal text differs")
            files[relative.as_posix()] = data
        rows[name] = row
    universal = {name for name, item in expected.items() if any(w["url"].endswith("-none-any.whl") for w in item.get("wheels", []))}
    if set(rows) != universal:
        raise ValueError("registry universal coverage differs from lock")
    return rows, files


def source_attribution(root: Path, lock: dict, wheels: dict) -> tuple[dict, dict]:
    manifest_path = "distribution/source-attribution.json"
    raw = (root / manifest_path).read_bytes()
    report = json.loads(raw)
    if report.get("schema_version") != 1 or report.get("publication_allowed") is not False:
        raise ValueError("invalid source attribution boundary")
    expected = {p["name"]: p for p in lock["package"] if "registry" in p.get("source", {}) and
                (p["name"] not in wheels or not wheels[p["name"]]["texts"])}
    rows, files = {}, {manifest_path: raw}
    for row in report["dependencies"]:
        name = row["name"]
        if name in rows or name not in expected:
            raise ValueError("duplicate or unknown source attribution")
        package = expected[name]
        if row["version"] != package["version"] or row["source"] != package["source"] or row["artifact"] != package.get("sdist"):
            raise ValueError("source attribution differs from lock")
        status = ("locked source legal texts retained; binary and complete obligations unreviewed" if row["texts"] else
                  "locked source legal text unavailable; redistribution unresolved")
        if row["status"] != status or (row["texts"] and row["artifact"] is None):
            raise ValueError("source attribution status differs")
        for text in row["texts"]:
            relative = Path(text["retained"])
            target = root / relative
            boundary = (root / "distribution/source-licenses" / name).resolve()
            member = Path(text["source_path"])
            if relative.is_absolute() or ".." in relative.parts or target.is_symlink() or not target.resolve().is_relative_to(boundary):
                raise ValueError("source legal path escapes boundary")
            if member.is_absolute() or ".." in member.parts or relative != Path("distribution/source-licenses") / name / member:
                raise ValueError("source legal member differs")
            data = target.read_bytes()
            if not data.strip() or hashlib.sha256(data).hexdigest() != text["sha256"]:
                raise ValueError("source legal text differs")
            files[relative.as_posix()] = data
        rows[name] = row
    if set(rows) != set(expected):
        raise ValueError("source attribution coverage differs")
    return rows, files


def platform_attribution(root: Path, lock: dict) -> tuple[dict, dict]:
    manifest_path = "distribution/platform-attribution.json"
    raw = (root / manifest_path).read_bytes()
    report = json.loads(raw)
    if report.get("schema_version") != 1 or report.get("publication_allowed") is not False:
        raise ValueError("invalid platform attribution boundary")
    packages = {p["name"]: p for p in lock["package"] if "registry" in p.get("source", {})}
    rows, files = {}, {manifest_path: raw}
    for row in report["dependencies"]:
        name = row["name"]
        if name in rows or name not in packages:
            raise ValueError("duplicate or unknown platform package")
        package = packages[name]
        if row["version"] != package["version"] or row["source"] != package["source"]:
            raise ValueError("platform package differs from lock")
        expected = {w["url"]: w for w in package.get("wheels", [])}
        seen = set()
        for item in row["artifacts"]:
            artifact = item["artifact"]
            url = artifact["url"]
            if url in seen or expected.get(url) != artifact:
                raise ValueError("platform artifact differs from lock")
            seen.add(url)
            filename = url.rsplit("/", 1)[-1].removesuffix(".whl")
            for text in item["texts"]:
                relative = Path(text["retained"])
                target = root / relative
                boundary = (root / "distribution/platform-licenses" / name / filename).resolve()
                member = Path(text["source_path"])
                if relative.is_absolute() or ".." in relative.parts or target.is_symlink() or not target.resolve().is_relative_to(boundary):
                    raise ValueError("platform legal path escapes boundary")
                if member.is_absolute() or ".." in member.parts or relative != Path("distribution/platform-licenses") / name / filename / member:
                    raise ValueError("platform legal member differs")
                data = target.read_bytes()
                if not data.strip() or hashlib.sha256(data).hexdigest() != text["sha256"]:
                    raise ValueError("platform legal text differs")
                files[relative.as_posix()] = data
        if not expected or seen != set(expected):
            raise ValueError("platform artifact coverage differs from lock")
        rows[name] = {"artifacts": len(seen), "artifacts_with_legal_text": sum(bool(a["texts"]) for a in row["artifacts"]),
                      "status": "artifact legal-file inventory only; source and complete obligations unreviewed"}
    return rows, files


def upstream_attribution(root: Path, lock: dict) -> tuple[dict, dict]:
    manifest_path = "distribution/upstream-attribution.json"
    raw = (root / manifest_path).read_bytes()
    report = json.loads(raw)
    if report.get("schema_version") != 1 or report.get("publication_allowed") is not False:
        raise ValueError("invalid upstream attribution boundary")
    packages = {p["name"]: p for p in lock["package"] if "registry" in p.get("source", {})}
    rows, files = {}, {manifest_path: raw}
    for row in report["dependencies"]:
        name = row["name"]
        if name in rows or name not in packages:
            raise ValueError("duplicate or unknown upstream package")
        package = packages[name]
        if row["version"] != package["version"] or row["source"] != package["source"] or row["tag"] != row["version"]:
            raise ValueError("upstream package differs from lock")
        artifacts = row["artifacts"]
        if set(artifacts) != {"wheel", "sdist"} or artifacts["wheel"] not in package.get("wheels", []) or artifacts["sdist"] != package.get("sdist") or not artifacts["sdist"]:
            raise ValueError("upstream artifacts differ from lock")
        if not re.fullmatch(r"[a-f0-9]{40}", row["revision"]) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", row["repository"]):
            raise ValueError("invalid upstream source reference")
        if not row["anchors"] or {a["artifact_kind"] for a in row["anchors"]} != set(artifacts):
            raise ValueError("incomplete upstream binding")
        for anchor in row["anchors"]:
            if not re.fullmatch(r"[a-f0-9]{64}", anchor["sha256"]):
                raise ValueError("invalid upstream anchor hash")
            for field in ("member", "upstream_path"):
                path = Path(anchor[field])
                if path.is_absolute() or ".." in path.parts or "\\" in anchor[field]:
                    raise ValueError("unsafe upstream anchor path")
        if not row["texts"]:
            raise ValueError("upstream legal texts missing")
        for text in row["texts"]:
            relative = Path(text["retained"])
            target = root / relative
            boundary = (root / "distribution/upstream-licenses" / name).resolve()
            member = Path(text["upstream_path"])
            if relative.is_absolute() or ".." in relative.parts or target.is_symlink() or not target.resolve().is_relative_to(boundary):
                raise ValueError("upstream legal path escapes boundary")
            if member.is_absolute() or ".." in member.parts or relative != Path("distribution/upstream-licenses") / name / member:
                raise ValueError("upstream legal member differs")
            data = target.read_bytes()
            if not data.strip() or hashlib.sha256(data).hexdigest() != text["sha256"]:
                raise ValueError("upstream legal text differs")
            files[relative.as_posix()] = data
        rows[name] = "version-bound upstream legal text retained; complete obligations unreviewed"
    return rows, files


def matching_source_attribution(root: Path, lock: dict) -> tuple[dict, dict]:
    manifest_path = "distribution/matching-source-attribution.json"
    raw = (root / manifest_path).read_bytes()
    report = json.loads(raw)
    if report.get("schema_version") != 1 or report.get("publication_allowed") is not False:
        raise ValueError("invalid matching-source attribution boundary")
    packages = {p["name"]: p for p in lock["package"] if "git" in p.get("source", {})}
    rows, files = {}, {manifest_path: raw}
    for row in report["dependencies"]:
        name = row["name"]
        if name in rows or name not in packages:
            raise ValueError("duplicate or unknown matching-source package")
        package = packages[name]
        if row["version"] != package["version"] or row["source"] != package["source"] or row["pinned_revision"] != package["source"]["git"].rsplit("#", 1)[-1]:
            raise ValueError("matching source differs from lock")
        for field in ("pinned_revision", "licensed_revision", "runtime_tree"):
            if not re.fullmatch(r"[a-f0-9]{40}", row[field]):
                raise ValueError("immutable matching-source references required")
        for field in ("package_path", "runtime_path"):
            path = Path(row[field])
            if not row[field] or path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe matching-source path")
        if row["runtime_path"] != row["package_path"] + "/src" or not row["runtime_files"]:
            raise ValueError("runtime source scope differs")
        seen = set()
        for source in row["runtime_files"]:
            path = Path(source["path"])
            if source["path"] in seen or path.is_absolute() or ".." in path.parts or not path.is_relative_to(row["runtime_path"]):
                raise ValueError("runtime source inventory differs")
            seen.add(source["path"])
            if source["mode"] not in ("100644", "100755") or not re.fullmatch(r"[a-f0-9]{40}", source["git_blob"]) or not re.fullmatch(r"[a-f0-9]{64}", source["sha256"]):
                raise ValueError("invalid runtime source hash")
        if not row["texts"]:
            raise ValueError("matching-source legal text missing")
        for text in row["texts"]:
            member = Path(text["source_path"])
            relative = Path(text["retained"])
            target = root / relative
            boundary = (root / "distribution/matching-source-licenses" / name).resolve()
            if member.parent != Path(row["package_path"]) or member.name not in ("LICENSE", "NOTICE"):
                raise ValueError("matching-source legal member differs")
            if target.is_symlink() or not target.resolve().is_relative_to(boundary) or relative != Path("distribution/matching-source-licenses") / name / member.name:
                raise ValueError("matching-source legal path escapes boundary")
            data = target.read_bytes()
            if not data.strip() or hashlib.sha256(data).hexdigest() != text["sha256"]:
                raise ValueError("matching-source legal text differs")
            files[relative.as_posix()] = data
        rows[name] = "matching runtime-only upstream legal texts retained; pinned packaging and complete obligations unreviewed"
    return rows, files


def prepare(root: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("output must not exist")
    project = tomllib.loads((root / "pyproject.toml").read_text())
    lock = tomllib.loads((root / "uv.lock").read_text())
    files = {}
    for path in sorted((root / "src").rglob("*")):
        if "__pycache__" in path.parts:
            continue
        if path.is_symlink():
            raise ValueError("source symlinks are not allowed")
        if path.is_file():
            if path.suffix != ".py":
                raise ValueError(f"unreviewed source file: {path.name}")
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    if not files:
        raise ValueError("runtime source is missing")
    config = (root / "pyproject.toml").read_text()
    config, count = re.subn(
        r'(\[tool\.hatch\.build\.targets\.sdist\]\n)include = \[[^\n]*\]',
        r'\1include = ["/src", "/pyproject.toml", "/uv.lock", "/README.md", "/CONTRIBUTING.md", "/LICENSE", "/NOTICE", "/distribution.json", "/distribution"]',
        config,
    )
    if count != 1:
        raise ValueError("sdist boundary was not recognized")
    files["pyproject.toml"] = config.encode()
    files["uv.lock"] = (root / "uv.lock").read_bytes()
    for name in ("README.md", "CONTRIBUTING.md"):
        files[name] = (root / "distribution" / name).read_bytes()
    for name in ("LICENSE", "NOTICE"):
        files[name] = (root / name).read_bytes()
        if not files[name].strip():
            raise ValueError("owner legal text is empty")
    attribution, attribution_files = dependency_attribution(root, lock)
    files.update(attribution_files)
    registry, registry_files = registry_attribution(root, lock)
    files.update(registry_files)
    attribution.update(registry)
    sources, source_files = source_attribution(root, lock, registry)
    files.update(source_files)
    platforms, platform_files = platform_attribution(root, lock)
    files.update(platform_files)
    upstream, upstream_files = upstream_attribution(root, lock)
    files.update(upstream_files)
    matching, matching_files = matching_source_attribution(root, lock)
    files.update(matching_files)
    manifest = {
        "schema_version": 1,
        "publication": "not authorized",
        "anonymous_install": "unverified; private dependency access required",
        "owner_license": "Apache-2.0; owner code only; see LICENSE and NOTICE",
        "required_notices": "unresolved pending dependency license review",
        "requirements": project["project"]["dependencies"],
        "build_requirements": project["build-system"]["requires"],
        "dependencies": [
            {"name": item["name"], "version": item.get("version"),
             "source": item.get("source"),
             "visibility": "private access required" if "git" in item.get("source", {}) else "registry or local; not independently verified",
             "license": attribution[item["name"]]["status"] if item["name"] in attribution else "unreviewed; redistribution blocked",
             **({"source_legal_status": sources[item["name"]]["status"]} if item["name"] in sources else {}),
             **({"platform_legal_inventory": platforms[item["name"]]} if item["name"] in platforms else {}),
             **({"upstream_legal_status": upstream[item["name"]]} if item["name"] in upstream else {}),
             **({"matching_runtime_legal_status": matching[item["name"]]} if item["name"] in matching else {})}
            for item in lock["package"]
        ],
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())},
        "scan": "bounded credential-pattern scan; not a claim of complete secret detection",
    }
    files["distribution.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    for name, data in files.items():
        scan(name, data)
    output.mkdir(parents=True)
    for name, data in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return manifest


def verify_artifacts(source: Path, dist: Path) -> None:
    expected = {p.relative_to(source).as_posix(): p.read_bytes()
                for p in source.rglob("*") if p.is_file()}
    wheel, = dist.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            scan(name, archive.read(name))
        for legal in ("LICENSE", "NOTICE"):
            if legal not in expected:
                continue
            matches = [name for name in archive.namelist()
                       if name.endswith(".dist-info/licenses/" + legal)]
            if len(matches) != 1 or archive.read(matches[0]) != expected[legal]:
                raise ValueError("wheel owner legal text missing or changed")
    archive_path, = dist.glob("*.tar.gz")
    with tarfile.open(archive_path) as archive:
        members = [m for m in archive.getmembers() if not m.isdir()]
        actual = {}
        for member in members:
            name = member.name.partition("/")[2]
            if not member.isfile() or name in actual:
                raise ValueError("invalid snapshot archive member")
            data = archive.extractfile(member).read()
            scan(name, data)
            actual[name] = data
        actual.pop("PKG-INFO", None)
        if actual != expected:
            raise ValueError("snapshot archive differs from reviewed source tree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dist", type=Path)
    args = parser.parse_args()
    if args.verify_dist:
        verify_artifacts(args.output, args.verify_dist)
    else:
        prepare(Path(__file__).resolve().parents[1], args.output)
