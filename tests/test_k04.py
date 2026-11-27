import subprocess
from unittest.mock import patch
import localfs.main as main


def test_ffprobe_failure(tmp_path):
    video = tmp_path / "test.mp4"
    video.write_bytes(b"fake video")

    with patch.object(
        main, "resolve_media_path",
        return_value=str(video)
    ):
        with patch.object(
            main.subprocess, "run",
            side_effect=subprocess.CalledProcessError(
                1, "ffprobe"
            )
        ) as mock_run:
            result = main.get_media_metadata("test.mp4")

            assert mock_run.call_args.kwargs["check"] is True
            assert result["filename"] == "test.mp4"
            assert "duration" not in result