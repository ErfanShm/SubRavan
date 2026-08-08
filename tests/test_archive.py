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
    srt = (
        b"1\n00:00:01,000 --> 00:00:02,000\nHello\n\n"
        b"2\n00:00:03,000 --> 00:00:04,000\nWorld\n"
    )
    zip_path = _make_zip(
        tmp_path / "pack.zip",
        {
            "season/ep1.srt": srt,
            "readme.txt": b"ignore me",
            "season/ep1.mkv": b"not a real video",
        },
    )
    found = extract_archive(zip_path, tmp_path, delete_archive=True, flatten=True)
    assert len(found) == 1
    assert found[0] == tmp_path / "ep1.srt"
    assert found[0].is_file()
    assert not zip_path.exists()


def test_extract_blocks_zip_slip(tmp_path: Path):
    zip_path = tmp_path / "evil.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        info = zipfile.ZipInfo("../escape.srt")
        zf.writestr(info, b"1\n00:00:01,000 --> 00:00:02,000\nHi\n")

    dest = tmp_path / "safe"
    # Flatten uses basename only, so "../escape.srt" becomes safe/escape.srt
    found = extract_archive(zip_path, dest, delete_archive=True, flatten=True)
    assert not (tmp_path / "escape.srt").exists()
    assert all(dest.resolve() in p.resolve().parents or p.parent == dest for p in found)


def test_collect_extracts_into_project_folder_and_removes_zip(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    project = tmp_path / "Show"
    project.mkdir()
    loose = project / "loose.srt"
    loose.write_bytes(srt)
    zip_path = _make_zip(
        project / "bundle.zip",
        {"nested/a.srt": srt, "b.ass": b"[Script Info]\n"},
    )
    sources = collect_subtitle_sources([loose, zip_path])
    names = sorted(p.name for p in sources)
    assert names == ["a.srt", "b.ass", "loose.srt"]
    assert (project / "a.srt").is_file()
    assert (project / "b.ass").is_file()
    assert not zip_path.exists()


def test_discover_ignores_root_files_uses_project_folder(tmp_path: Path):
    srt = b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "root-only.srt").write_bytes(srt)
    project = input_dir / "X-Men S02"
    project.mkdir()
    zip_path = _make_zip(project / "eps.zip", {"one.srt": srt})
    (project / "two.srt").write_bytes(srt)

    discovered = discover_inputs(input_dir)
    assert {p.name for p in discovered} == {"eps.zip", "two.srt"}

    settings = Settings(INPUT_DIR=input_dir, OUTPUT_DIR=tmp_path / "output")
    resolved = resolve_sources(settings)
    assert {p.name for p in resolved} == {"one.srt", "two.srt"}
    assert (project / "one.srt").is_file()
    assert not zip_path.exists()
