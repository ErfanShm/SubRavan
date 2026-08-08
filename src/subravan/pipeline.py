from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from subravan.archive import collect_subtitle_sources, is_archive
from subravan.config import Settings, get_settings
from subravan.io import SUPPORTED_EXTENSIONS, read_cues, write_ass
from subravan.llm.client import create_client
from subravan.llm.translate import configure_concurrency, translate_cues
from subravan.standards import apply_standards

logger = logging.getLogger(__name__)


def _is_source_file(path: Path) -> bool:
    if path.name.endswith(".fa.ass"):
        return False
    return path.suffix.lower() in SUPPORTED_EXTENSIONS or is_archive(path)


def project_output_relative(source: Path, input_dir: Path) -> Path:
    """input/Show/ep.srt → Show/ep.fa.ass"""
    try:
        rel = source.resolve().relative_to(input_dir.resolve())
    except ValueError:
        return Path(f"{source.stem}.fa.ass")
    parts = list(rel.parts[:-1])
    name = f"{source.stem}.fa.ass"
    return Path(*parts, name) if parts else Path(name)


def output_path_for(
    source: Path,
    output_dir: Path,
    input_dir: Path | None = None,
) -> Path:
    if input_dir is None:
        return output_dir / f"{source.stem}.fa.ass"
    return output_dir / project_output_relative(source, input_dir)


def should_skip(
    source: Path,
    output_dir: Path,
    input_dir: Path | None = None,
) -> bool:
    target = output_path_for(source, output_dir, input_dir)
    return target.is_file() and target.stat().st_size > 0


def discover_inputs(input_dir: Path) -> list[Path]:
    """Subs/zips only inside project folders (not loose in input/)."""
    if not input_dir.is_dir():
        return []

    loose = [p for p in input_dir.iterdir() if p.is_file() and _is_source_file(p)]
    if loose:
        logger.warning(
            "Ignoring %s file(s) in %s root — put them in a project folder",
            len(loose),
            input_dir,
        )

    files: list[Path] = []
    for project in sorted(input_dir.iterdir()):
        if not project.is_dir() or project.name.startswith("."):
            continue
        for path in sorted(project.iterdir()):
            if path.is_file() and _is_source_file(path):
                files.append(path)
    return files


def resolve_sources(
    settings: Settings,
    paths: list[Path] | None = None,
) -> list[Path]:
    raw = paths if paths is not None else discover_inputs(settings.input_dir)
    if not raw:
        return []

    if paths is not None:
        filtered: list[Path] = []
        root = settings.input_dir.resolve()
        for path in raw:
            path = Path(path)
            try:
                rel = path.resolve().relative_to(root)
            except ValueError:
                filtered.append(path)
                continue
            if len(rel.parts) == 1 and path.is_file():
                logger.warning(
                    "Ignoring %s — place it inside a project folder under %s",
                    path.name,
                    settings.input_dir,
                )
                continue
            filtered.append(path)
        raw = filtered

    return collect_subtitle_sources(raw)


def _log_standards(name: str, report) -> None:
    soft = [w for w in report.warnings if "reading speed" in w or "exceeds" in w]
    hard = [w for w in report.warnings if w not in soft]
    for warning in hard:
        logger.warning("%s: %s", name, warning)
    if soft:
        logger.info("%s: %s soft subtitle notes (CPS / line length)", name, len(soft))
    if report.removed_empty:
        logger.info("%s: removed %s empty cue(s)", name, report.removed_empty)


def process_file(source: Path, settings: Settings | None = None) -> Path | None:
    settings = settings or get_settings()
    settings.output_dir.mkdir(parents=True, exist_ok=True)

    target = output_path_for(source, settings.output_dir, settings.input_dir)
    if should_skip(source, settings.output_dir, settings.input_dir):
        logger.info("Skipping (already exists): %s", target)
        return None

    cues = read_cues(source)
    client = create_client(settings)
    translated = translate_cues(cues, client, settings)
    cleaned, report = apply_standards(translated)
    _log_standards(source.name, report)

    write_ass(cleaned, target, title=f"{source.stem} (fa)")
    logger.info("Wrote %s (%s cues)", target, len(cleaned))
    return target


def fix_rtl_file(path: Path) -> Path:
    path = Path(path)
    cues = read_cues(path)
    cleaned, report = apply_standards(cues)
    _log_standards(path.name, report)
    write_ass(cleaned, path, title=path.stem)
    logger.info("Fixed RTL on %s (%s cues)", path, len(cleaned))
    return path


def fix_rtl_all(
    settings: Settings | None = None,
    *,
    paths: list[Path] | None = None,
) -> dict[str, list[str]]:
    settings = settings or get_settings()
    if paths is None:
        out = settings.output_dir
        paths = sorted(out.rglob("*.fa.ass")) if out.is_dir() else []
    else:
        paths = [
            p
            for p in collect_subtitle_sources(list(paths))
            if p.suffix.lower() in {".ass", ".ssa"}
        ]

    summary: dict[str, list[str]] = {"written": [], "failed": []}
    if not paths:
        logger.warning("No ASS files to fix")
        return summary

    for path in paths:
        try:
            fix_rtl_file(path)
            summary["written"].append(str(path))
        except Exception:
            logger.exception("Failed to fix RTL on %s", path)
            summary["failed"].append(str(path))
    return summary


def process_all(
    settings: Settings | None = None,
    *,
    paths: list[Path] | None = None,
) -> dict[str, list[str]]:
    settings = settings or get_settings()
    sources = resolve_sources(settings, paths)
    configure_concurrency(settings.concurrency)

    summary: dict[str, list[str]] = {"written": [], "skipped": [], "failed": []}
    if not sources:
        logger.warning(
            "No input files under project folders in %s",
            settings.input_dir,
        )
        return summary

    def _one(source: Path) -> tuple[str, str]:
        try:
            result = process_file(source, settings)
            if result is None:
                return "skipped", str(source)
            return "written", str(result)
        except Exception:
            logger.exception("Failed to process %s", source)
            return "failed", str(source)

    workers = min(settings.concurrency, len(sources))
    if workers <= 1:
        outcomes = [_one(s) for s in sources]
    else:
        logger.info("Processing %s files with up to %s workers", len(sources), workers)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(pool.map(_one, sources))

    for status, path in outcomes:
        summary[status].append(path)
    return summary
