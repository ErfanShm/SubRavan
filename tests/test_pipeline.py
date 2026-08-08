from pathlib import Path

from subravan.pipeline import output_path_for, project_output_relative, should_skip


def test_output_path_for_flat_fallback():
    assert output_path_for(Path("input/episode1.srt"), Path("output")) == Path(
        "output/episode1.fa.ass"
    )


def test_project_output_mirrors_folder():
    input_dir = Path("input")
    source = Path("input/X-Men S02/ep1.srt")
    assert project_output_relative(source, input_dir) == Path("X-Men S02/ep1.fa.ass")
    assert output_path_for(source, Path("output"), input_dir) == Path(
        "output/X-Men S02/ep1.fa.ass"
    )


def test_should_skip(tmp_path: Path):
    input_dir = tmp_path / "input" / "Show"
    input_dir.mkdir(parents=True)
    source = input_dir / "show.srt"
    source.write_text("dummy", encoding="utf-8")
    out_dir = tmp_path / "out"
    assert should_skip(source, out_dir, tmp_path / "input") is False

    target = out_dir / "Show" / "show.fa.ass"
    target.parent.mkdir(parents=True)
    target.write_text("[Script Info]\n", encoding="utf-8")
    assert should_skip(source, out_dir, tmp_path / "input") is True
