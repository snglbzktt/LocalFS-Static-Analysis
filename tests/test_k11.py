from unittest.mock import patch
from click.testing import CliRunner
import localfs.main as main


def test_cli_add_user():
    runner = CliRunner()

    with patch("getpass.getpass", return_value="Test1234"):
        with patch.object(main, "add_user") as mock_add:
            result = runner.invoke(
                main.main, ["--add-user", "test_user"]
            )

            assert result.exit_code == 0, repr(result.exception)
            mock_add.assert_called_once_with(
                "test_user", "Test1234"
            )


def test_cli_remove_user():
    runner = CliRunner()

    with patch.object(main, "user_exists", return_value=True):
        with patch.object(main, "remove_user") as mock_remove:
            result = runner.invoke(
                main.main, ["--remove-user", "test_user"]
            )

            assert result.exit_code == 0, repr(result.exception)
            mock_remove.assert_called_once_with("test_user")