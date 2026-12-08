"""Main CLI entry point for OTTU."""

import click

from ottu import __version__
from ottu.cli.cmd.device import device
from ottu.cli.cmd.run import run
from ottu.cli.context import CliContext
from ottu.errors import OttuError


class OttuCliError(click.ClickException):
    """Report an ottu error as one message, using the exit code of a usage error."""

    exit_code = 2


class OttuGroup(click.Group):
    """A command group that reports the errors of ottu without a traceback."""

    def invoke(self, ctx: click.Context) -> object:
        """Run the command, turning an ``OttuError`` into a clean CLI error."""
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
    """Entry point for the CLI."""
    cli()
