import subprocess
from unittest.mock import patch

import localfs.main as main


def test_ffprobe_failure(tmp_path):
    video = tmp_path / "test.mp4"
    video.write_bytes(b"fake video")
    ffprobe = str(tmp_path / "ffprobe")
    failure = subprocess.CalledProcessError(1, ffprobe)

    with (
        patch.object(main, "resolve_media_path", return_value=str(video)),
        patch.object(
            main, "resolve_media_tool", return_value=ffprobe
        ) as resolve_tool,
        patch.object(main.subprocess, "run", side_effect=failure) as run,
    ):
        result = main.get_media_metadata(video.name)

    resolve_tool.assert_called_once_with("ffprobe")
    run.assert_called_once_with(
        [ffprobe, "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", str(video)],
        capture_output=True, text=True, timeout=15, check=True, shell=False,
    )
    assert result["filename"] == video.name
    assert "duration" not in result
