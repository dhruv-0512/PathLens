"""Build a reproducible source archive without including raw runs or local caches."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

files = [Path(name) for name in ("LICENSE", "README.md", "M1.md", "pyproject.toml", ".gitignore")]
for root in ("docs", "scripts", "src", "tests", "work"):
    files.extend(p for p in Path(root).rglob("*") if p.is_file() and "__pycache__" not in p.parts
                 and p.suffix in {".py", ".sh", ".md", ".json", ".svg", ".png", ".txt"})
target = Path("outputs/PathLens-v0.3.0.zip")
target.parent.mkdir(exist_ok=True)
with ZipFile(target, "w") as archive:
    for path in sorted(files):
        info = ZipInfo(path.as_posix())
        info.external_attr = (0o100755 if path.suffix == ".sh" else 0o100644) << 16
        archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
print(sha256(target.read_bytes()).hexdigest(), target)
