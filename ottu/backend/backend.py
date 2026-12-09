"""Declarative embedded backend execution."""

import os
import queue
import re
import shlex
import string
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any, ClassVar, Protocol, cast

import psutil

from ottu.config import ProjectConfig
from ottu.errors import OttuConfigError
from ottu.yaml_file import load_yaml

from .builtins import BACKEND_BUILTINS
from .result import BackendCmdOutput, BackendCmdResult

PLACEHOLDERS = ("test_path", "name", "device", "address", "defines")
COMMAND_SETTINGS = ("command", "status", "retries", "idle_timeout", "extra_args")


class BackendDevice(Protocol):
    """Device interface a backend needs to render its command placeholders."""

    def backend_variables(self) -> dict[str, str]:
        """Return device values used to render backend command placeholders."""


@dataclass(frozen=True)
class CommandRun:
    """What a backend subprocess left behind: its combined output and exit."""

    stdout: bytes
    returncode: int
    timed_out: bool = False

    @staticmethod
    def run(
        command: Sequence[str],
        *,
        cwd: str | Path | None = None,
        idle_timeout: float | None = None,
    ) -> "CommandRun":
        """Run a command, capture its output, and kill it if it goes idle.

        A command is idle when it prints nothing for ``idle_timeout`` seconds;
        any output restarts the wait, so a slow but working command is never
        stopped. Without ``idle_timeout`` the command may run for as long as it
        needs. A killed command is reported as timed out, with the output it
        printed.
        """
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        pipe = cast(IO[bytes], process.stdout)
        output: queue.Queue[bytes] = queue.Queue()

        def read() -> None:
            # os.read returns what is available, so output without a newline counts.
            while chunk := os.read(pipe.fileno(), 4096):
                output.put(chunk)
            output.put(b"")

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        chunks: list[bytes] = []
        timed_out = False
        while True:
            try:
                chunk = output.get(timeout=idle_timeout)
            except queue.Empty:
                timed_out = True
                CommandRun._kill(process)
                break
            if not chunk:
                break
            chunks.append(chunk)
        process.wait()
        reader.join(1.0)
        pipe.close()
        return CommandRun(b"".join(chunks), process.returncode, timed_out)

    @staticmethod
    def _kill(process: subprocess.Popen[bytes]) -> None:
        """Kill a command and every process it started, on any operating system."""
        with suppress(psutil.NoSuchProcess):
            parent = psutil.Process(process.pid)
            # List the children first: killing the parent would orphan them.
            tree = [*parent.children(recursive=True), parent]
            for member in tree:
                with suppress(psutil.NoSuchProcess):
                    member.kill()


class _ToolNotFound(Exception):
    """The tool of a command does not exist, so retrying it is pointless."""

    def __init__(self, output: BackendCmdOutput) -> None:
        super().__init__(output.lines[0])
        self.output = output


@dataclass(frozen=True)
class BackendCmd:
    """One named command in a backend's ordered execution sequence."""

    name: str
    command: tuple[str, ...]
    status: str
    retries: int = 1
    idle_timeout: float | None = None
    extra_args: tuple[str, ...] = ()

    RETRY_DELAY_SECONDS: ClassVar[float] = 1.0
    COMMAND_NOT_FOUND: ClassVar[int] = 127
    COMMAND_NOT_EXECUTABLE: ClassVar[int] = 126

    def __post_init__(self) -> None:
        if self.retries < 1:
            raise ValueError("Backend command retries must be at least 1.")
        for argument in (*self.command, *self.extra_args):
            try:
                self._check_placeholders(argument)
            except ValueError as error:
                raise OttuConfigError(
                    f"Backend command '{self.name}': {error} (in {argument!r})."
                ) from error

    @classmethod
    def _check_placeholders(cls, template: str) -> None:
        """Reject a template that cannot be rendered with the known placeholders.

        A placeholder that is known but that the device lacks, such as
        ``{address}``, is valid here: it depends on the device, so it is only
        found when the command runs.
        """
        known = ", ".join(f"{{{name}}}" for name in PLACEHOLDERS)
        for _, field, spec, conversion in string.Formatter().parse(template):
            if field is None:
                continue
            base = re.split(r"[.\[]", field, maxsplit=1)[0]
            if base == "" or base.isdigit():
                raise ValueError(
                    f"positional placeholder '{{{field}}}' is not supported, "
                    f"use a name: {known}"
                )
            if base != field:
                raise ValueError(
                    f"placeholder '{{{field}}}' is not supported, "
                    "attributes and indexes cannot be used"
                )
            if base not in PLACEHOLDERS:
                raise ValueError(f"unknown placeholder '{{{base}}}', use {known}")
            if conversion not in (None, "r", "s", "a"):
                raise ValueError(f"unknown conversion '!{conversion}' in '{{{field}}}'")
            if spec:
                cls._check_placeholders(spec)

    def run(
        self,
        test_path: str | Path,
        device: BackendDevice,
        *,
        working_dir: str | Path | None = None,
        run_command: Callable[..., CommandRun] = CommandRun.run,
        defines: Sequence[str] = (),
        define_prefix: str = "-D",
        extra_args: Sequence[str] = (),
        sleep: Callable[[float], None] = time.sleep,
    ) -> BackendCmdOutput:
        """Run this command, retrying failures and idle timeouts as configured."""
        variables = device.backend_variables()
        variables.setdefault("device", "")
        variables["test_path"] = str(test_path)
        try:
            command = self._render(
                (*self.command, *self.extra_args, *extra_args),
                variables,
                defines,
                define_prefix,
            )
        except KeyError as error:
            # Only a placeholder that the device does not provide gets here.
            return BackendCmdOutput(
                self.name,
                (
                    f"No value for the placeholder {{{error.args[0]}}}: "
                    "the device does not provide it.",
                ),
                BackendCmdResult.FAILURE,
                self.COMMAND_NOT_EXECUTABLE,
            )
        try:
            for _ in range(self.retries - 1):
                output = self._attempt(command, working_dir, run_command)
                if output.result == BackendCmdResult.SUCCESS:
                    return output
                sleep(self.RETRY_DELAY_SECONDS)
            return self._attempt(command, working_dir, run_command)
        except _ToolNotFound as error:
            return error.output

    def _attempt(
        self,
        command: tuple[str, ...],
        working_dir: str | Path | None,
        run_command: Callable[..., CommandRun],
    ) -> BackendCmdOutput:
        """Run the rendered command once and describe how it ended.

        A command that cannot be started fails like one that the shell could
        not run, with the status 126 when it cannot be executed. When its tool
        does not exist, retrying is pointless: ``_ToolNotFound`` ends the
        attempts with the status 127.
        """
        try:
            completed = run_command(
                command,
                cwd=working_dir,
                idle_timeout=self.idle_timeout,
            )
        except OSError as error:
            not_found = isinstance(error, FileNotFoundError)
            output = BackendCmdOutput(
                self.name,
                (f"Cannot run '{command[0]}': {error.strerror or error}.",),
                BackendCmdResult.FAILURE,
                self.COMMAND_NOT_FOUND if not_found else self.COMMAND_NOT_EXECUTABLE,
            )
            if not_found:
                raise _ToolNotFound(output) from error
            return output
        return BackendCmdOutput.from_output(
            self.name,
            completed.stdout,
            completed.returncode,
            timed_out=completed.timed_out,
        )

    @staticmethod
    def _render(
        command: Sequence[str],
        variables: Mapping[str, str],
        defines: Sequence[str],
        define_prefix: str,
    ) -> tuple[str, ...]:
        """Render placeholders, expanding a standalone ``{defines}`` argument."""
        rendered_defines = [f"{define_prefix}{define}" for define in defines]
        values = {**variables, "defines": " ".join(rendered_defines)}
        arguments: list[str] = []
        for argument in command:
            if argument == "{defines}":
                arguments.extend(rendered_defines)
            else:
                arguments.append(argument.format_map(values))
        return tuple(arguments)


@dataclass(frozen=True)
class Backend:
    """An ordered sequence of commands loaded from a backend definition."""

    commands: tuple[BackendCmd, ...]
    define_prefix: str = "-D"

    @classmethod
    def load(cls, project_root: str | Path | None = None) -> "Backend":
        """Load the backend configured by a project configuration."""
        source = ProjectConfig.from_project_root(project_root).backend

        path = Path(source)
        if not path.is_absolute() and project_root is not None:
            path = Path(project_root) / path
        if path.is_file():
            return cls.from_yaml(path)
        try:
            return cls.from_name(source)
        except OttuConfigError as error:
            raise OttuConfigError(
                f"{error.message[:-1]} and no backend file {path} exists "
                "(the 'backend' setting).",
                ProjectConfig.file_for(project_root),
            ) from error

    @classmethod
    def from_name(cls, name: str) -> "Backend":
        """Load a built-in backend by name."""
        if name not in BACKEND_BUILTINS:
            raise OttuConfigError(
                f"Unknown backend '{name}': it is not a built-in backend "
                f"({', '.join(BACKEND_BUILTINS)})."
            )
        return cls.from_mapping(BACKEND_BUILTINS[name])

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Backend":
        """Load a backend definition from a YAML file."""
        value = load_yaml(path, "backend definition")
        if value is None:
            value = {}
        if not isinstance(value, Mapping):
            raise OttuConfigError(
                "The backend definition must be a mapping of named commands.", path
            )
        try:
            return cls.from_mapping(value)
        except OttuConfigError as error:
            raise error.with_path(path) from error

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "Backend":
        """Build a backend from a parsed YAML mapping of named commands."""
        options = {"define_prefix", "idle_timeout"}
        command_entries = [
            (name, item) for name, item in value.items() if name not in options
        ]
        if not command_entries:
            raise OttuConfigError("Backend must define at least one command.")
        define_prefix = value.get("define_prefix", "-D")
        if not isinstance(define_prefix, str):
            raise OttuConfigError("Backend 'define_prefix' must be a string.")
        default_idle_timeout = value.get("idle_timeout")
        cls._validate_idle_timeout(default_idle_timeout, "Backend idle_timeout")
        commands = tuple(
            cls._parse_command(name, item, default_idle_timeout)
            for name, item in command_entries
        )
        return cls(commands, define_prefix)

    @classmethod
    def _parse_command(
        cls,
        name: str,
        value: Any,
        default_idle_timeout: float | None,
    ) -> BackendCmd:
        """Parse one named command from its YAML mapping."""
        if not isinstance(value, Mapping):
            raise OttuConfigError(f"Backend command '{name}' must be a mapping.")
        unknown = sorted(str(key) for key in value if key not in COMMAND_SETTINGS)
        if unknown:
            raise OttuConfigError(
                f"Backend command '{name}' has unknown setting(s): "
                f"{', '.join(unknown)}. Known settings are: "
                f"{', '.join(COMMAND_SETTINGS)}."
            )
        command = cls._parse_arguments(name, value.get("command"))
        status = value.get("status", name)
        if not isinstance(status, str):
            raise OttuConfigError(f"Backend command '{name}' status must be a string.")
        retries = value.get("retries", 1)
        cls._validate_retries(retries, f"Backend command '{name}' retries")
        idle_timeout = value.get("idle_timeout", default_idle_timeout)
        cls._validate_idle_timeout(
            idle_timeout, f"Backend command '{name}' idle_timeout"
        )
        extra_args = value.get("extra_args", ())
        if (
            isinstance(extra_args, str)
            or not isinstance(extra_args, Sequence)
            or any(not isinstance(argument, str) for argument in extra_args)
        ):
            raise OttuConfigError(
                f"Backend command '{name}' extra_args must be a list of strings."
            )
        return BackendCmd(
            name, command, status, retries, idle_timeout, tuple(extra_args)
        )

    @staticmethod
    def _parse_arguments(name: str, value: Any) -> tuple[str, ...]:
        """Parse a command or argument list from YAML."""
        if isinstance(value, str):
            try:
                arguments = tuple(shlex.split(value))
            except ValueError as error:
                raise OttuConfigError(
                    f"Backend command '{name}' is not a valid command line "
                    f"({error}): {value!r}."
                ) from error
        elif isinstance(value, Sequence) and not isinstance(value, bytes):
            arguments = tuple(value)
        else:
            raise OttuConfigError(f"Backend command '{name}' must contain a command.")
        if not arguments or any(
            not isinstance(argument, str) for argument in arguments
        ):
            raise OttuConfigError(
                f"Backend command '{name}' must contain a command with "
                "string arguments."
            )
        return arguments

    @staticmethod
    def _validate_retries(value: Any, subject: str) -> None:
        if type(value) is not int or value < 1:
            raise OttuConfigError(f"{subject} must be a positive integer.")

    @staticmethod
    def _validate_idle_timeout(value: Any, subject: str) -> None:
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int | float) or value <= 0
        ):
            raise OttuConfigError(f"{subject} must be a positive number.")

    def __iter__(self) -> Iterator[BackendCmd]:
        """Return a fresh ordered iterator for one test execution."""
        return iter(self.commands)
