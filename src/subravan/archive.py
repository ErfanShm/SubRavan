from __future__ import annotations

import logging
import zipfile
from pathlib import Path

from subravan.io.readers import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)

ARCHIVE_EXTENSIONS = {".zip"}


def is_archive(path: Path) -> bool:
    return path.suffix.lower() in ARCHIVE_EXTENSIONS


def _unique_path(dest_dir: Path, filename: str) -> Path:
    """Pick dest_dir/filename, or filename_2, filename_3, ... if taken."""
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    n = 2
    while True:
        candidate = dest_dir / f"{stem}_{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def extract_archive(
    archive: Path,
    dest_dir: Path,
    *,
    delete_archive: bool = True,
    flatten: bool = True,
) -> list[Path]:
    """Extract subtitle files from a zip into dest_dir.

    By default files are flattened into ``dest_dir`` (basename only), then the
    zip is deleted when at least one subtitle was extracted.
    """
    archive = Path(archive)
    dest_dir = Path(dest_dir)
    if not is_archive(archive):
        raise ValueError(f"Unsupported archive type: {archive.suffix}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    dest_resolved = dest_dir.resolve()

    with zipfile.ZipFile(archive, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            suffix = Path(name).suffix.lower()
            if suffix not in SUPPORTED_EXTENSIONS:
                continue

            if flatten:
                target = _unique_path(dest_dir, Path(name).name)
            else:
                target = (dest_dir / name).resolve()
                try:
                    target.relative_to(dest_resolved)
                except ValueError:
                    logger.warning("Blocked unsafe zip path: %s", name)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)

            with zf.open(info) as src, open(target, "wb") as out:
                out.write(src.read())
            extracted.append(target)

    extracted = sorted(extracted)
    logger.info(
        "Extracted %s → %s subtitle file(s) into %s",
        archive.name,
        len(extracted),
        dest_dir,
    )

    if delete_archive:
        if extracted:
            try:
                archive.unlink()
                logger.info("Removed archive %s", archive.name)
            except OSError as exc:
                logger.warning("Could not remove archive %s: %s", archive.name, exc)
        else:
            logger.warning(
                "No subtitle files in %s; leaving the zip in place",
                archive.name,
            )

    return extracted


def collect_subtitle_sources(
    paths: list[Path],
    *,
    extract_root: Path | None = None,
) -> list[Path]:
    """Expand subtitle files and zips into a deduped list of subtitle paths.

    Zips extract into their parent project folder (or ``extract_root``), then
    the zip file is removed.
    """
    sources: list[Path] = []
    seen: set[Path] = set()

    for path in paths:
        path = Path(path)
        if is_archive(path):
            dest = extract_root if extract_root is not None else path.parent
            for sub in extract_archive(path, dest, delete_archive=True, flatten=True):
                resolved = sub.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    sources.append(sub)
        elif path.suffix.lower() in SUPPORTED_EXTENSIONS:
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                sources.append(path)
        else:
            logger.warning("Skipping unsupported input: %s", path.name)

    return sources
