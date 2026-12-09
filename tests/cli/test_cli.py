"""Tests for CLI setup and entry-point behavior."""

import click
import pytest
from click.testing import CliRunner
from ottu.cli.main import _show_warning, cli


@pytest.fixture
def runner():
    """Provide a CLI runner for testing."""
    return CliRunner()


def test_cli_version(runner):
    result = runner.invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip()


def test_cli_help(runner):
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "On-target testing utility" in result.output


def test_cli_prints_other_warnings_as_python_does(capsys):
    _show_warning("careful", UserWarning, "file.py", 3)

    assert "file.py:3: UserWarning: careful" in capsys.readouterr().err


def test_main(monkeypatch):
    called = False

    def mock_cli():
        nonlocal called
        called = True

    monkeypatch.setattr("ottu.cli.main.cli", mock_cli)
    from ottu.cli.main import main

    main()
    assert called


def test_main_exits_with_70_and_shows_the_traceback_when_ottu_has_a_bug(
    monkeypatch, capsys
):
    def broken_cli():
        raise RuntimeError("a bug inside ottu")

    monkeypatch.setattr("ottu.cli.main.cli", broken_cli)
    from ottu.cli.main import main

    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code == 70
    error = capsys.readouterr().err
    assert "Traceback (most recent call last):" in error
    assert 'raise RuntimeError("a bug inside ottu")' in error
    assert error.rstrip().endswith(
        "ottu: internal error: RuntimeError: a bug inside ottu\n"
        "This is a bug in ottu. Please report it with the traceback above."
    )


@pytest.mark.parametrize("code", [0, 1, 2])
def test_main_keeps_the_exit_status_that_the_command_chose(monkeypatch, code):
    def finishing_cli():
        raise SystemExit(code)

    monkeypatch.setattr("ottu.cli.main.cli", finishing_cli)
    from ottu.cli.main import main

    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code == code


def test_main_leaves_an_interrupt_to_the_user(monkeypatch):
    def interrupted_cli():
        raise KeyboardInterrupt

    monkeypatch.setattr("ottu.cli.main.cli", interrupted_cli)
    from ottu.cli.main import main

    with pytest.raises(KeyboardInterrupt):
        main()


def test_cli_options_create_context(tmp_path):
    working_dir = tmp_path / "work"
    working_dir.mkdir()
    (tmp_path / ".ottu").touch()

    with click.Context(cli) as context:
        cli.callback.__wrapped__(context, str(working_dir))

    assert context.obj.project_root == tmp_path
    assert context.obj.working_dir == working_dir
