"""Generic parser: reads device output and delegates the verdict to subclasses."""

from collections.abc import Callable
from dataclasses import dataclass, field
from time import monotonic
from typing import Protocol

from ..framing import DeviceOutputFrame
from ..opts import DeviceOutputOpts
from ..result import DeviceOutput, DeviceOutputResult

Clock = Callable[[], float]


class DeviceOutputConnection(Protocol):
    """Connection interface the parser reads device output from."""

    def readline(self) -> bytes:
        """Read one line from the connected device."""


@dataclass(frozen=True)
class DeviceOutputParser:
    """Read and interpret output from an open device connection."""

    opts: DeviceOutputOpts
    clock: Clock = field(default=monotonic, kw_only=True)

    def parse(self, connection: DeviceOutputConnection) -> DeviceOutput:
        """Read output until the frame ends or idle, and return the result.

        A delimited frame that never ends is a truncated run and fails.
        """
        idle_timeout = self.opts.idle_timeout
        idle_deadline = self.clock() + idle_timeout
        frame = DeviceOutputFrame(self.opts.framed_output_opts)
        pending = b""
        while not frame.ended:
            chunk = connection.readline()
            if not chunk:
                if self.clock() >= idle_deadline:
                    break
                continue
            idle_deadline = self.clock() + idle_timeout
            # A read timeout can return half a line; keep it until the newline arrives.
            pending += chunk
            if pending.endswith(b"\n"):
                frame.feed(self.line_parser(pending))
                pending = b""
        if pending and not frame.ended:
            frame.feed(self.line_parser(pending))
        frame.verify_current()
        if frame.truncated:
            return DeviceOutput(frame.lines, DeviceOutputResult.FAIL)
        return self.all_lines_parser(list(frame.lines))

    def line_parser(self, line: bytes) -> str:
        """Parse a single output line."""
        return line.decode(errors="replace").rstrip("\r\n")

    def all_lines_parser(self, lines: list[str]) -> DeviceOutput:
        """Parse captured lines into a test output that cannot be judged."""
        return DeviceOutput(tuple(lines), DeviceOutputResult.UNVERIFIED)
