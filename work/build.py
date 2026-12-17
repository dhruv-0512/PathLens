"""Build outputs/PathLens-M1.pyz from the source checkout and work/runner.py."""

from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
Path("outputs").mkdir(exist_ok=True)
with ZipFile("outputs/PathLens-M1.pyz","w",ZIP_DEFLATED) as z:
    z.write("work/runner.py","__main__.py")
    for f in Path("src").rglob("*.py"):
        z.write(f,f.relative_to("src"))
