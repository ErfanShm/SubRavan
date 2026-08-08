import zipfile
from pathlib import Path

from subravan.archive import collect_subtitle_sources, extract_archive, is_archive
from subravan.config import Settings
from subravan.pipeline import discover_inputs, resolve_sources


def _make_zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def test_is_archive():
    assert is_archive(Path("subs.zip"))
    assert not is_archive(Path("subs.srt"))


def test_extract_archive_flattens_and_deletes_zip(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHello\n"
    zip_path = _make_zip(
        tmp_path / "pack.zip",
        {"season/ep1.srt": srt, "readme.txt": b"x"},
    )
    found = extract_archive(zip_path, tmp_path)
    assert found == [tmp_path / "ep1.srt"]
    assert not zip_path.exists()


def test_extract_skips_duplicates(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    (tmp_path / "ep1.srt").write_bytes(srt)
    zip_path = _make_zip(tmp_path / "pack.zip", {"folder/ep1.srt": srt})
    assert extract_archive(zip_path, tmp_path) == []
    assert not (tmp_path / "ep1_2.srt").exists()
    assert not zip_path.exists()


def test_collect_extracts_into_project_folder(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    project = tmp_path / "Show"
    project.mkdir()
    loose = project / "loose.srt"
    loose.write_bytes(srt)
    zip_path = _make_zip(project / "bundle.zip", {"a.srt": srt})
    sources = collect_subtitle_sources([loose, zip_path])
    assert sorted(p.name for p in sources) == ["a.srt", "loose.srt"]
    assert not zip_path.exists()


def test_discover_ignores_nested_output_and_fa_ass(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    input_dir = tmp_path / "input"
    project = input_dir / "Show"
    nested = project / "output" / "Show"
    nested.mkdir(parents=True)
    (project / "ep1.srt").write_bytes(srt)
    (nested / "ep1.fa.ass").write_text("[Script Info]\n", encoding="utf-8")
    assert [p.name for p in discover_inputs(input_dir)] == ["ep1.srt"]


def test_discover_project_folder_only(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "root-only.srt").write_bytes(srt)
    project = input_dir / "Show"
    project.mkdir()
    zip_path = _make_zip(project / "eps.zip", {"one.srt": srt})
    (project / "two.srt").write_bytes(srt)

    assert {p.name for p in discover_inputs(input_dir)} == {"eps.zip", "two.srt"}

    settings = Settings(INPUT_DIR=input_dir, OUTPUT_DIR=tmp_path / "output")
    resolved = resolve_sources(settings)
    assert {p.name for p in resolved} == {"one.srt", "two.srt"}
    assert not zip_path.exists()
