from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer

from subravan.config import get_settings
from subravan.pipeline import fix_rtl_all, process_all

app = typer.Typer(
    name="subravan",
    help="SubRavan: translate subtitles to casual Persian ASS.",
    no_args_is_help=True,
)


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s %(message)s",
    )


@app.callback()
def main() -> None:
    """SubRavan: translate subtitles to casual Persian ASS."""


@app.command("process")
def process_cmd(
    paths: Optional[list[Path]] = typer.Argument(
        None,
        help="Optional .srt/.ass/.vtt/.zip files. Defaults to INPUT_DIR.",
        exists=True,
        dir_okay=False,
        readable=True,
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging"),
) -> None:
    """Translate new subtitle files (and zips) in the input folder."""
    _configure_logging(verbose)
    settings = get_settings()

    file_paths = list(paths) if paths else None
    summary = process_all(settings, paths=file_paths)

    typer.echo(
        f"Done. written={len(summary['written'])} "
        f"skipped={len(summary['skipped'])} "
        f"failed={len(summary['failed'])}"
    )
    if summary["failed"]:
        raise typer.Exit(code=1)


@app.command("fix-rtl")
def fix_rtl_cmd(
    paths: Optional[list[Path]] = typer.Argument(
        None,
        help="ASS files or zips of ASS. Defaults to all *.fa.ass in OUTPUT_DIR.",
        exists=True,
        dir_okay=False,
        readable=True,
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Debug logging"),
) -> None:
    """Re-fix RTL on already generated ASS (no LLM call)."""
    _configure_logging(verbose)
    settings = get_settings()
    file_paths = list(paths) if paths else None
    summary = fix_rtl_all(settings, paths=file_paths)
    typer.echo(
        f"Done. fixed={len(summary['written'])} failed={len(summary['failed'])}"
    )
    if summary["failed"]:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
