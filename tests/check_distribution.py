"""Check both artifacts before publishing a release from this checkout."""

import subprocess
import tarfile
import tomllib
import zipfile
from pathlib import Path


def check_entries(archive, paths, expected, read):
    if len(paths) != len(set(paths)) or set(paths) != set(expected):
        raise SystemExit(f"Unexpected manifest for {archive.name}: {set(paths) ^ set(expected)}")
    for path, original in expected.items():
        if original and read(path) != Path(original).read_bytes():
            raise SystemExit(f"{path} differs from {original}")
    print(f"{archive.name}: verified {len(paths)} files")


def main():
    version = tomllib.loads(Path("pyproject.toml").read_text("utf-8"))["project"]["version"]
    base = f"django_blog-{version}"
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")[:-1]
    source = {
        f"{base}/{p}": p
        for p in tracked
        if p.startswith(("src/django_blog/", "example/", "tests/", "docs/"))
        or p in {"LICENSE", "CHANGELOG.md", "pyproject.toml", "README.md"}
    }
    source[f"{base}/PKG-INFO"] = None
    archive = Path("dist") / f"{base}.tar.gz"
    with tarfile.open(archive, "r:gz") as sdist:
        if any(not (entry.isfile() or entry.isdir()) for entry in sdist):
            raise SystemExit("Unexpected link or device in source archive")
        paths = [entry.name for entry in sdist if entry.isfile()]
        if f"{base}/.gitignore" in paths:
            source[f"{base}/.gitignore"] = ".gitignore"
        check_entries(archive, paths, source, lambda name: sdist.extractfile(name).read())

    package = {p.removeprefix("src/"): p for p in tracked if p.startswith("src/django_blog/")}
    metadata = f"{base}.dist-info"
    for name in ("METADATA", "WHEEL", "RECORD"):
        package[f"{metadata}/{name}"] = None
    package[f"{metadata}/licenses/LICENSE"] = "LICENSE"
    archive = Path("dist") / f"{base}-py3-none-any.whl"
    with zipfile.ZipFile(archive) as wheel:
        check_entries(archive, wheel.namelist(), package, wheel.read)


if __name__ == "__main__":
    main()
