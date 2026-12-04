"""Declarative embedded backend execution."""

import os
import queue
import shlex
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any, ClassVar, cast

import psutil
import yaml

from ottu.backend.builtins import BACKEND_BUILTINS
from ottu.config import ProjectConfig
from ottu.device import Device

from .result import BackendCmdOutput, BackendCmdResult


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

    def run(
        self,
        test_path: str | Path,
        device: Device,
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
        command = self._render(
            (*self.command, *self.extra_args, *extra_args),
            variables,
            defines,
            define_prefix,
        )
        for attempt in range(1, self.retries + 1):
            completed = run_command(
                command,
                cwd=working_dir,
                idle_timeout=self.idle_timeout,
            )
            output = BackendCmdOutput.from_output(
                self.name,
                completed.stdout,
                completed.returncode,
                timed_out=completed.timed_out,
            )
            if output.result == BackendCmdResult.SUCCESS or attempt == self.retries:
                return output
            sleep(self.RETRY_DELAY_SECONDS)
        raise AssertionError("Command execution ended without a result.")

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
        return cls.from_name(source)

    @classmethod
    def from_name(cls, name: str) -> "Backend":
        """Load a built-in backend by name."""
        if name not in BACKEND_BUILTINS:
            raise ValueError(f"Unknown backend '{name}'.")
        return cls.from_mapping(BACKEND_BUILTINS[name])

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Backend":
        """Load a backend definition from a YAML file."""
        with Path(path).open(encoding="utf-8") as definition:
            value = yaml.safe_load(definition) or {}
        return cls.from_mapping(value)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "Backend":
        """Build a backend from named legacy or structured command entries."""
        options = {"define_prefix", "program_attempts", "idle_timeout"}
        command_entries = [
            (name, item) for name, item in value.items() if name not in options
        ]
        if not command_entries:
            raise ValueError("Backend must define at least one command.")
        define_prefix = value.get("define_prefix", "-D")
        if not isinstance(define_prefix, str):
            raise ValueError("Backend 'define_prefix' must be a string.")
        default_idle_timeout = value.get("idle_timeout")
        cls._validate_idle_timeout(default_idle_timeout, "idle_timeout")
        program_attempts = value.get("program_attempts", 3)
        cls._validate_retries(program_attempts, "program_attempts")
        commands = tuple(
            cls._parse_command(
                name,
                item,
                default_idle_timeout=default_idle_timeout,
                legacy_program_attempts=program_attempts,
            )
            for name, item in command_entries
        )
        return cls(commands, define_prefix)

    @classmethod
    def _parse_command(
        cls,
        name: str,
        value: Any,
        *,
        default_idle_timeout: float | None,
        legacy_program_attempts: int,
    ) -> BackendCmd:
        """Parse one named command in legacy or structured form."""
        if isinstance(value, Mapping):
            command = cls._parse_arguments(name, value.get("command"))
            status = value.get("status", name)
            retries = value.get("retries", 1)
            idle_timeout = value.get("idle_timeout", default_idle_timeout)
            extra_args_value = value.get("extra_args", ())
            extra_args = (
                ()
                if isinstance(extra_args_value, Sequence)
                and not isinstance(extra_args_value, (str, bytes))
                and not extra_args_value
                else cls._parse_arguments(f"{name} extra_args", extra_args_value)
            )
            if not isinstance(status, str):
                raise ValueError(f"Backend command '{name}' status must be a string.")
        else:
            command = cls._parse_arguments(name, value)
            status = name
            retries = legacy_program_attempts if name == "program" else 1
            idle_timeout = default_idle_timeout
            extra_args = ()
        cls._validate_retries(retries, f"command '{name}' retries")
        cls._validate_idle_timeout(idle_timeout, f"command '{name}' idle_timeout")
        return BackendCmd(name, command, status, retries, idle_timeout, extra_args)

    @staticmethod
    def _parse_arguments(name: str, value: Any) -> tuple[str, ...]:
        """Parse a command or argument list from YAML."""
        if isinstance(value, str):
            arguments = tuple(shlex.split(value))
        elif isinstance(value, Sequence) and not isinstance(value, bytes):
            arguments = tuple(value)
        else:
            raise ValueError(f"Backend command '{name}' must contain a command.")
        if not arguments or any(
            not isinstance(argument, str) for argument in arguments
        ):
            raise ValueError(
                f"Backend command '{name}' must contain a command with "
                "string arguments."
            )
        return arguments

    @staticmethod
    def _validate_retries(value: Any, label: str) -> None:
        if type(value) is not int or value < 1:
            raise ValueError(f"Backend '{label}' must be a positive integer.")

    @staticmethod
    def _validate_idle_timeout(value: Any, label: str) -> None:
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int | float) or value <= 0
        ):
            raise ValueError(f"Backend '{label}' must be a positive number.")

    def __iter__(self) -> Iterator[BackendCmd]:
        """Return a fresh ordered iterator for one test execution."""
        return iter(self.commands)
