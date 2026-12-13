"""Deterministic local Anki add-on archive; only explicitly listed files are packed."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "anki_review_lookup"
FILES = (
    "__init__.py", "core.py", "integration.py", "config.json", "config.md", "manifest.json",
)


def build():
    sources = [(PACKAGE / name, name) for name in FILES]
    license_file = ROOT / "LICENSE"
    if license_file.exists() or license_file.is_symlink():
        sources.append((license_file, "LICENSE"))
    for source, _ in sources:
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Expected regular, non-symlink source: {source}")
    destination = ROOT / "dist" / "review-lookup-0.1.0.ankiaddon"
    destination.parent.mkdir(exist_ok=True)
    with ZipFile(destination, "w") as archive:
        for source, name in sources:
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes())
    return destination


if __name__ == "__main__":
    print(build())
