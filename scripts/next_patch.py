"""Choose a patch from the package line and the repository's existing tags."""

from pathlib import Path
import re
import sys
import tomllib


def choose_patch(version, revision, tags):
    major, minor, _ = version.split(".")
    prefix = f"v{major}.{minor}."
    patches = []
    for tag, sha in tags:
        if tag.startswith(prefix) and re.fullmatch(r"0|[1-9][0-9]*", tag[len(prefix):]):
            if sha == revision:
                return tag
            patches.append(int(tag[len(prefix):]))
    return prefix + str(max(patches, default=-1) + 1)


if __name__ == "__main__":
    package = tomllib.loads(Path("pyproject.toml").read_text())
    rows = (line.rstrip().split("\t") for line in sys.stdin)
    print(choose_patch(package["project"]["version"], sys.argv[1], rows))
