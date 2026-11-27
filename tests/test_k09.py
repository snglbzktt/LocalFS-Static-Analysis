
from unittest.mock import patch

import pytest
import localfs.main as main


MB = 1024 * 1024


@pytest.mark.parametrize("size, expected", [
    (MB - 1, "small"),
    (MB, "medium"),
    (MB + 1, "medium"),
    (100 * MB - 1, "medium"),
    (100 * MB, "large"),
    (100 * MB + 1, "large"),
])
def test_size_filter_boundaries(size, expected):
    with patch.object(main.os.path, "getsize", return_value=size):
        for category in ("small", "medium", "large"):
            result = main._matches_size_filter(
                "test.mp4", category
            )
            assert result == (category == expected)


@pytest.mark.parametrize("size_filter", ["", "unknown"])
def test_unrestricted_size_filter(size_filter):
    with patch.object(main.os.path, "getsize", return_value=MB):
        assert main._matches_size_filter(
            "test.mp4", size_filter
        ) is True


@pytest.mark.parametrize("order, expected", [
    ("asc", ["a.mp4", "b.mp4"]),
    ("desc", ["b.mp4", "a.mp4"]),
])
def test_sort_by_date(order, expected):
    files = [{"name": "b.mp4"}, {"name": "a.mp4"}]

    with patch.object(
        main.os.path,
        "getmtime",
        side_effect=lambda path: (
            100 if path.endswith("a.mp4") else 200
        ),
    ):
        main._sort_files(files, ".", "date", order)

    assert [file["name"] for file in files] == expected

