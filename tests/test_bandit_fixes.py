import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

from localfs import config, main


def make_executable(directory, name):
    directory.mkdir(exist_ok=True)
    executable = directory / (f"{name}.exe" if os.name == "nt" else name)
    executable.touch()
    executable.chmod(0o700)
    return executable


@pytest.mark.parametrize("name", ["ffprobe", "ffmpeg"])
def test_media_tool_ignores_current_relative_and_media_paths(name, tmp_path, monkeypatch, test_config):
    cwd = tmp_path / "cwd"
    current = make_executable(cwd, name)
    make_executable(cwd / "relative", name)
    media = make_executable(Path(config.MEDIA_FOLDER), name)
    installed = make_executable(tmp_path / "installed", name)
    monkeypatch.chdir(cwd)
    monkeypatch.delenv(f"LOCALFS_{name.upper()}_PATH", raising=False)
    monkeypatch.setenv("PATH", os.pathsep.join(("", str(current.parent), "relative", str(media.parent), str(installed.parent))))

    assert main.resolve_media_tool(name) == str(installed.resolve())


def test_media_tool_override_must_be_absolute_and_outside_media(tmp_path, monkeypatch, test_config):
    installed = make_executable(tmp_path / "installed", "ffprobe")
    media = make_executable(Path(config.MEDIA_FOLDER), "ffprobe")
    monkeypatch.setenv("PATH", str(installed.parent))
    monkeypatch.setenv("LOCALFS_FFPROBE_PATH", str(installed))
    assert main.resolve_media_tool("ffprobe") == str(installed.resolve())

    for rejected in (installed.name, str(media)):
        monkeypatch.setenv("LOCALFS_FFPROBE_PATH", rejected)
        assert main.resolve_media_tool("ffprobe") is None


def test_posix_media_tool_rejects_group_writable_install_dir(tmp_path, monkeypatch, test_config):
    if os.name != "posix":
        pytest.skip("POSIX permission bits")
    writable = make_executable(tmp_path / "writable", "ffprobe")
    writable.parent.chmod(0o770)
    monkeypatch.delenv("LOCALFS_FFPROBE_PATH", raising=False)
    monkeypatch.setenv("PATH", str(writable.parent))

    assert main.resolve_media_tool("ffprobe") is None


def test_probe_uses_resolved_executable_and_checks_status(tmp_path, media_dir, test_config):
    executable = make_executable(tmp_path / "installed", "ffprobe")
    media = media_dir / "probe.mp4"
    media.write_bytes(b"media")
    output = json.dumps({"format": {"duration": "1.5"}, "streams": [{"codec_type": "video", "width": 32}]})
    with patch.object(main, "_METADATA_CACHE", {}), patch.object(main, "resolve_media_tool", return_value=str(executable)), patch.object(main.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output)) as run:
        meta = main.get_media_metadata(media.name)

    assert meta["duration"] == 1.5
    assert meta["width"] == 32
    assert run.call_args.args[0][0] == str(executable)
    assert run.call_args.args[0][-1] == str(media)
    assert run.call_args.kwargs["check"] is True
    assert run.call_args.kwargs["shell"] is False
    assert run.call_args.kwargs["timeout"] == 15


@pytest.mark.parametrize("failure", ["missing", "exit", "timeout", "invalid-json"])
def test_probe_failure_keeps_basic_metadata(tmp_path, media_dir, test_config, caplog, failure):
    executable = make_executable(tmp_path / "installed", "ffprobe")
    media = media_dir / "private-name.mp4"
    media.write_bytes(b"media")
    errors = {
        "exit": subprocess.CalledProcessError(1, [str(executable), str(media)]),
        "timeout": subprocess.TimeoutExpired([str(executable), str(media)], 15),
    }
    caplog.set_level("DEBUG")
    with patch.object(main, "_METADATA_CACHE", {}), patch.object(main, "resolve_media_tool", return_value=None if failure == "missing" else str(executable)), patch.object(main.subprocess, "run", side_effect=errors.get(failure), return_value=subprocess.CompletedProcess([], 0, "[]")) as run:
        meta = main.get_media_metadata(media.name)

    assert meta["filename"] == media.name
    assert meta["size"] == 5
    assert "duration" not in meta
    assert media.name not in caplog.text
    if failure == "missing":
        run.assert_not_called()


@pytest.mark.parametrize("available", [True, False])
def test_thumbnail_uses_resolved_executable_or_records_failure(tmp_path, media_dir, thumb_dir, available):
    executable = make_executable(tmp_path / "installed", "ffmpeg")
    source = media_dir / "video.mp4"
    target = thumb_dir / "video.jpg"
    main._thumbnail_pending.add(source.name)
    with patch.object(main, "resolve_media_tool", return_value=str(executable) if available else None), patch.object(main.subprocess, "run") as run:
        result = main._generate_thumbnail_task(source.name, source, target.name, target, thumb_dir)

    assert result is available
    assert source.name not in main._thumbnail_pending
    assert (source.name in main._thumbnail_failed) is not available
    if available:
        assert run.call_args.args[0][0] == str(executable)
        assert run.call_args.args[0][2] == str(source)
        assert str(target) in run.call_args.args[0]
        assert run.call_args.kwargs == {"check": True, "shell": False}
    else:
        run.assert_not_called()


def test_activity_log_failure_does_not_disclose_paths(client, caplog):
    with client.application.test_request_context(), patch.object(main.os, "makedirs", side_effect=PermissionError("private-path")):
        main.log_activity("denied", {"user": "private-user"})

    assert "Could not prepare the activity log directory" in caplog.text
    assert "private-path" not in caplog.text
    assert "private-user" not in caplog.text
