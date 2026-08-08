from __future__ import annotations

import logging
import zipfile
from pathlib import Path

from subravan.io.readers import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)

ARCHIVE_EXTENSIONS = {".zip"}


def is_archive(path: Path) -> bool:
    return path.suffix.lower() in ARCHIVE_EXTENSIONS


def extract_archive(archive: Path, dest_dir: Path) -> list[Path]:
    """Extract subtitle files into dest_dir (flat). Skip existing names. Delete zip."""
    archive = Path(archive)
    dest_dir = Path(dest_dir)
    if not is_archive(archive):
        raise ValueError(f"Unsupported archive type: {archive.suffix}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    skipped = 0

    with zipfile.ZipFile(archive, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            if Path(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            target = dest_dir / name
            if target.exists():
                logger.info("Already have %s — skip from %s", name, archive.name)
                skipped += 1
                continue
            with zf.open(info) as src, open(target, "wb") as out:
                out.write(src.read())
            extracted.append(target)

    extracted = sorted(extracted)
    logger.info(
        "Extracted %s → %s new, %s already present",
        archive.name,
        len(extracted),
        skipped,
    )

    if extracted or skipped:
        try:
            archive.unlink()
            logger.info("Removed archive %s", archive.name)
        except OSError as exc:
            logger.warning("Could not remove %s: %s", archive.name, exc)
    else:
        logger.warning("No subtitles in %s; leaving zip", archive.name)

    return extracted


def collect_subtitle_sources(paths: list[Path]) -> list[Path]:
    """Expand zips into their parent folder; return deduped subtitle paths."""
    sources: list[Path] = []
    seen: set[Path] = set()

    for path in paths:
        path = Path(path)
        if is_archive(path):
            for sub in extract_archive(path, path.parent):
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
