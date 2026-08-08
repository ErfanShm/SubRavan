from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from subravan.archive import collect_subtitle_sources, is_archive
from subravan.config import Settings, get_settings
from subravan.io import SUPPORTED_EXTENSIONS, read_cues, write_ass
from subravan.llm.client import create_client
from subravan.llm.translate import configure_concurrency, translate_cues
from subravan.standards import apply_standards
from subravan.video import is_video, transcribe_to_cues

logger = logging.getLogger(__name__)


def _is_processable(path: Path) -> bool:
    return (
        path.suffix.lower() in SUPPORTED_EXTENSIONS
        or is_video(path)
        or is_archive(path)
    )


def project_output_relative(source: Path, input_dir: Path) -> Path:
    """Map an input source to a path under output/, mirroring the project folder.

    input/X-Men S02/ep1.srt → X-Men S02/ep1.fa.ass
    """
    try:
        rel = source.resolve().relative_to(input_dir.resolve())
    except ValueError:
        return Path(f"{source.stem}.fa.ass")

    parts = list(rel.parts[:-1])
    filename = f"{source.stem}.fa.ass"
    return Path(*parts, filename) if parts else Path(filename)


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
    """Find subs/zips/videos only inside project subfolders of input/ (not the root)."""
    if not input_dir.is_dir():
        return []

    root_loose = [
        p
        for p in input_dir.iterdir()
        if p.is_file() and _is_processable(p)
    ]
    if root_loose:
        logger.warning(
            "Ignoring %s file(s) directly in %s — put them in a project folder "
            "(e.g. input/X-Men S02/)",
            len(root_loose),
            input_dir,
        )

    files: list[Path] = []
    for project in sorted(input_dir.iterdir()):
        if not project.is_dir() or project.name.startswith("."):
            continue
        for path in sorted(project.rglob("*")):
            if not path.is_file() or not _is_processable(path):
                continue
            # Skip already-extracted trees; zips are expanded during resolve.
            if ".extracted" in path.parts:
                continue
            files.append(path)
    return files


def resolve_sources(
    settings: Settings,
    paths: list[Path] | None = None,
) -> list[Path]:
    """Turn input paths (subs + zips) into concrete subtitle/video files to process."""
    raw = paths if paths is not None else discover_inputs(settings.input_dir)
    if not raw:
        return []

    # Explicit CLI paths that sit in input/ root are rejected (must be in a folder).
    if paths is not None:
        filtered: list[Path] = []
        input_resolved = settings.input_dir.resolve()
        for path in raw:
            path = Path(path)
            try:
                rel = path.resolve().relative_to(input_resolved)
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

    videos = [p for p in raw if is_video(p)]
    expandable = [p for p in raw if not is_video(p)]
    # Extract each zip beside itself: <project>/.extracted/<zip-stem>/
    subs = collect_subtitle_sources(expandable, extract_root=None)
    return [*subs, *videos]


def process_file(source: Path, settings: Settings | None = None) -> Path | None:
    """Translate one subtitle file to Farsi ASS. Returns output path, or None if skipped."""
    settings = settings or get_settings()
    settings.output_dir.mkdir(parents=True, exist_ok=True)

    target = output_path_for(source, settings.output_dir, settings.input_dir)
    if should_skip(source, settings.output_dir, settings.input_dir):
        logger.info("Skipping (already exists): %s", target)
        return None

    if is_video(source):
        cues = transcribe_to_cues(source)
    else:
        cues = read_cues(source)

    client = create_client(settings)
    translated = translate_cues(cues, client, settings)
    cleaned, report = apply_standards(translated)

    for warning in report.warnings:
        logger.warning("%s: %s", source.name, warning)
    if report.removed_empty:
        logger.info("%s: removed %s empty cue(s)", source.name, report.removed_empty)

    write_ass(cleaned, target, title=f"{source.stem} (fa)")
    logger.info("Wrote %s (%s cues)", target, len(cleaned))
    return target


def fix_rtl_file(path: Path) -> Path:
    """Re-apply RTL marks on an existing ASS/SRT without re-translating."""
    path = Path(path)
    cues = read_cues(path)
    cleaned, report = apply_standards(cues)
    for warning in report.warnings:
        logger.warning("%s: %s", path.name, warning)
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
        paths = collect_subtitle_sources(list(paths), extract_root=None)
        paths = [p for p in paths if p.suffix.lower() in {".ass", ".ssa"}]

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
    """Process discovered or given paths (including zips). Returns summary."""
    settings = settings or get_settings()
    sources = resolve_sources(settings, paths)
    configure_concurrency(settings.concurrency)

    summary: dict[str, list[str]] = {"written": [], "skipped": [], "failed": []}

    if not sources:
        logger.warning(
            "No input files found under project folders in %s "
            "(create e.g. input/My Show/ and put .srt/.zip there)",
            settings.input_dir,
        )
        return summary

    def _one(source: Path) -> tuple[str, str]:
        try:
            result = process_file(source, settings)
            if result is None:
                return "skipped", str(source)
            return "written", str(result)
        except NotImplementedError as exc:
            logger.error("%s", exc)
            return "failed", str(source)
        except Exception:
            logger.exception("Failed to process %s", source)
            return "failed", str(source)

    workers = min(settings.concurrency, len(sources))
    if workers <= 1 or len(sources) == 1:
        outcomes = [_one(source) for source in sources]
    else:
        logger.info("Processing %s files with up to %s workers", len(sources), workers)
        outcomes = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_one, source) for source in sources]
            for fut in as_completed(futures):
                outcomes.append(fut.result())

    for status, path in outcomes:
        summary[status].append(path)

    return summary
