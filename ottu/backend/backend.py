"""Declarative embedded backend execution."""

from __future__ import annotations

import os
import queue
import shlex
import subprocess
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import IO, Any, ClassVar, cast

import psutil
import yaml

from ottu.backend.builtins import BACKEND_BUILTINS
from ottu.config import ProjectConfig
from ottu.device import Device
from ottu.report import TestReport, TestReportNotifier, TestStatus
from ottu.test_path import TestPath


class BackendCmdResult(IntEnum):
    """Outcome of a backend command execution."""

    SUCCESS = 0
    FAILURE = 1
    TIMEOUT = 2


@dataclass(frozen=True)
class BackendCmdOutput:
    """The name, output lines, outcome and return code of one backend subprocess."""

    name: str
    lines: tuple[str, ...]
    result: BackendCmdResult
    returncode: int

    @classmethod
    def from_output(
        cls,
        name: str,
        output: str | bytes | None,
        returncode: int,
        *,
        timed_out: bool = False,
    ) -> BackendCmdOutput:
        """Split captured subprocess output into lines.

        A command that was killed for being idle is a timeout. Otherwise only a
        zero return code is a success. Invalid bytes are replaced, so decoding
        never raises while a failure is being reported.
        """
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        if timed_out:
            result = BackendCmdResult.TIMEOUT
        elif returncode == 0:
            result = BackendCmdResult.SUCCESS
        else:
            result = BackendCmdResult.FAILURE
        return cls(name, tuple((output or "").strip().splitlines()), result, returncode)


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
    ) -> CommandRun:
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
class Backend:
    """A YAML-defined backend with optional build and program commands.

    ``define_prefix`` is written in front of every build define that fills the
    ``{defines}`` placeholder: ``-D`` for most compilers, or something else
    (even empty) for toolchains that take defines another way.

    Programming a device can fail for transient reasons, such as a dropped USB
    transfer, so the program command is attempted up to ``program_attempts``
    times before its failure is returned. The build command is never retried.

    A command that prints nothing for ``idle_timeout`` seconds is killed and
    reported as a timeout. Output restarts the wait, so long builds that keep
    printing are not stopped. Without it, a command may stay silent forever.
    """

    build: tuple[str, ...] | None = None
    program: tuple[str, ...] | None = None
    define_prefix: str = "-D"
    program_attempts: int = 3
    idle_timeout: float | None = None

    RETRY_DELAY_SECONDS: ClassVar[float] = 1.0

    @classmethod
    def load(cls, project_root: str | Path | None = None) -> Backend:
        """Load the backend configured by a project configuration."""
        source = ProjectConfig.from_project_root(project_root).backend

        path = Path(source)
        if not path.is_absolute() and project_root is not None:
            path = Path(project_root) / path
        if path.is_file():
            return cls.from_yaml(path)
        return cls.from_name(source)

    @classmethod
    def from_name(cls, name: str) -> Backend:
        """Load a built-in backend by name."""
        if name not in BACKEND_BUILTINS:
            raise ValueError(f"Unknown backend '{name}'.")
        return cls.from_mapping(BACKEND_BUILTINS[name])

    @classmethod
    def from_yaml(cls, path: str | Path) -> Backend:
        """Load a backend definition from a YAML file."""
        with Path(path).open(encoding="utf-8") as definition:
            value = yaml.safe_load(definition) or {}
        return cls.from_mapping(value)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> Backend:
        """Build a backend from a parsed YAML mapping."""
        raw_steps = value
        commands = {
            name: cls._parse_command(name, raw_steps[name])
            for name in ("build", "program")
            if name in raw_steps
        }
        if not commands:
            raise ValueError("Backend must define at least one command.")
        define_prefix = raw_steps.get("define_prefix", cls.define_prefix)
        if not isinstance(define_prefix, str):
            raise ValueError("Backend 'define_prefix' must be a string.")
        program_attempts = raw_steps.get("program_attempts", cls.program_attempts)
        if type(program_attempts) is not int or program_attempts < 1:
            raise ValueError("Backend 'program_attempts' must be a positive integer.")
        idle_timeout = raw_steps.get("idle_timeout", cls.idle_timeout)
        if idle_timeout is not None and (
            isinstance(idle_timeout, bool)
            or not isinstance(idle_timeout, int | float)
            or idle_timeout <= 0
        ):
            raise ValueError("Backend 'idle_timeout' must be a positive number.")
        return cls(
            **commands,
            define_prefix=define_prefix,
            program_attempts=program_attempts,
            idle_timeout=idle_timeout,
        )

    @staticmethod
    def _parse_command(name: str, value: str | Sequence[str]) -> tuple[str, ...]:
        """Parse one command from a YAML string or argument sequence."""
        command = tuple(shlex.split(value)) if isinstance(value, str) else tuple(value)
        if not command or any(not isinstance(argument, str) for argument in command):
            raise ValueError(f"Backend command '{name}' must contain a command.")
        return command

    def run(
        self,
        test_path: TestPath,
        device: Device,
        *,
        working_dir: str | Path | None = None,
        run_command: Callable[..., CommandRun] = CommandRun.run,
        notifier: TestReportNotifier | None = None,
        defines: Sequence[str] = (),
        sleep: Callable[[float], None] = time.sleep,
    ) -> list[BackendCmdOutput]:
        """Run backend commands for a resolved device.

        Each stage is announced through the notifier, if given, and returns the
        output of its command, in order.
        ``defines`` are bare ``NAME=value`` strings for the build step only. They
        fill the ``{defines}`` placeholder, and a build command without it
        ignores them. A failed or timed out program command is retried, pausing
        between attempts. A command that still fails is not raised: its output,
        with the failing result, ends the returned list and later stages are
        skipped.
        """
        variables = device.backend_variables()
        variables.setdefault("device", "")
        variables["test_path"] = str(test_path.absolute_path)
        outputs: list[BackendCmdOutput] = []
        for name, configured_command, status, step_defines, attempts in (
            ("build", self.build, TestStatus.BUILDING, defines, 1),
            ("program", self.program, TestStatus.FLASHING, (), self.program_attempts),
        ):
            if configured_command is None:
                continue
            command = self._render(configured_command, variables, step_defines)
            if notifier is not None:
                notifier.notify(TestReport(test_path, status, device=device))
            for attempt in range(1, attempts + 1):
                completed = run_command(
                    command,
                    cwd=working_dir,
                    idle_timeout=self.idle_timeout,
                )
                output = BackendCmdOutput.from_output(
                    name,
                    completed.stdout,
                    completed.returncode,
                    timed_out=completed.timed_out,
                )
                if output.result != BackendCmdResult.SUCCESS and attempt < attempts:
                    sleep(self.RETRY_DELAY_SECONDS)
                    continue
                outputs.append(output)
                break
            if outputs[-1].result != BackendCmdResult.SUCCESS:
                break
        return outputs

    def _render(
        self,
        command: tuple[str, ...],
        variables: Mapping[str, str],
        defines: Sequence[str],
    ) -> tuple[str, ...]:
        """Render the placeholders of a command, expanding ``{defines}``.

        Alone as an argument, ``{defines}`` becomes one argument per define;
        inside a larger argument the defines are joined with spaces.
        """
        rendered_defines = [f"{self.define_prefix}{define}" for define in defines]
        values = {**variables, "defines": " ".join(rendered_defines)}
        arguments: list[str] = []
        for argument in command:
            if argument == "{defines}":
                arguments.extend(rendered_defines)
            else:
                arguments.append(argument.format_map(values))
        return tuple(arguments)
