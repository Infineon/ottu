"""Results returned by backend command executions."""

from dataclasses import dataclass
from enum import IntEnum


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
    ) -> "BackendCmdOutput":
        """Split captured subprocess output into lines."""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        if timed_out:
            result = BackendCmdResult.TIMEOUT
        elif returncode == 0:
            result = BackendCmdResult.SUCCESS
        else:
            result = BackendCmdResult.FAILURE
        return cls(name, tuple((output or "").strip().splitlines()), result, returncode)
