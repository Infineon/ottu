"""Main CLI entry point for OTTU."""

import sys
import traceback
import warnings
from typing import TextIO

import click

from ottu import __version__
from ottu.cli.cmd.device import device
from ottu.cli.cmd.run import run
from ottu.cli.context import CliContext
from ottu.cli.status import COULD_NOT_RUN, INTERNAL_ERROR
from ottu.errors import OttuError, OttuWarning


class OttuCliError(click.ClickException):
    """Report an ottu error as one message, with the status of a run that cannot run."""

    exit_code = COULD_NOT_RUN


def _show_warning(
    message: Warning | str,
    category: type[Warning],
    filename: str,
    lineno: int,
    file: TextIO | None = None,
    line: str | None = None,
) -> None:
    """Print an ottu warning as one line, and any other as Python does."""
    if issubclass(category, OttuWarning):
        click.echo(f"Warning: {message}", err=True)
    else:
        click.echo(
            warnings.formatwarning(message, category, filename, lineno, line),
            err=True,
            nl=False,
        )


class OttuGroup(click.Group):
    """A command group that reports the errors of ottu without a traceback."""

    def invoke(self, ctx: click.Context) -> object:
        """Run the command, turning an ``OttuError`` into a clean CLI error.

        An ``OttuWarning``, such as an observer that failed, is printed as a
        one-line warning every time it happens.
        """
        with warnings.catch_warnings():
            warnings.simplefilter("always", OttuWarning)
            warnings.showwarning = _show_warning
            try:
                return super().invoke(ctx)
            except OttuError as error:
                raise OttuCliError(str(error)) from error


@click.group(cls=OttuGroup)
@click.option(
    "--working-dir",
    type=click.Path(path_type=str),
    help="Override the current working directory.",
)
@click.version_option(version=__version__)
@click.pass_context
def cli(ctx: click.Context, working_dir: str | None) -> None:
    """ottu - On-target testing utility for embedded boards."""
    ctx.obj = CliContext.discover(working_dir=working_dir)


cli.add_command(device)
cli.add_command(run)


def main() -> None:
    """Entry point for the CLI.

    An exception that nothing handled is a bug of ottu, not a failed test. It
    exits with its own status, so that a job can tell the two apart, and the
    traceback stays visible for the bug report. Python would exit with the
    status 1, which means that a test failed.
    """
    try:
        cli()
    except Exception as error:
        traceback.print_exc()
        click.echo(
            f"ottu: internal error: {type(error).__name__}: {error}\n"
            "This is a bug in ottu. Please report it with the traceback above.",
            err=True,
        )
        sys.exit(INTERNAL_ERROR)
