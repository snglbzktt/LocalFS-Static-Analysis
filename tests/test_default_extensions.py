import pytest

from localfs.main import list_media_files


@pytest.mark.parametrize("extension", [".wav", ".flac", ".png", ".gif"])
def test_default_filter_accepts_media_extension(tmp_path, extension):
    filename = f"sample{extension}"
    (tmp_path / filename).touch()
    (tmp_path / "unlisted.xyz").touch()

    files, _ = list_media_files(tmp_path)

    assert files == [filename]
