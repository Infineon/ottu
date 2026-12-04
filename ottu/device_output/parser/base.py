"""Generic parser: reads device output and delegates the verdict to subclasses."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic

from ottu.device import DeviceConnection

from ..framing import DeviceOutputFrame
from ..opts import DeviceOutputOpts, DeviceOutputParserType
from ..result import DeviceOutput, DeviceOutputResult

Clock = Callable[[], float]


@dataclass(frozen=True)
class DeviceOutputParser:
    """Read and interpret output from an open device connection."""

    opts: DeviceOutputOpts
    clock: Clock = field(default=monotonic, kw_only=True)

    @classmethod
    def create(
        cls,
        test_path: Path,
        opts: DeviceOutputOpts | None = None,
        *,
        clock: Clock = monotonic,
    ) -> DeviceOutputParser:
        """Select the parser for a test.

        Without options, new default ones are used. With the auto parser, a
        sibling .exp file selects expected-output matching; otherwise the output
        is checked as Unity output, and is unverified when it is not.
        """
        # Imported here because the subclasses import this module.
        from .expected import DeviceOutputParserExpected
        from .unity import DeviceOutputParserUnity

        opts = opts if opts is not None else DeviceOutputOpts()
        expected_file = DeviceOutputParserExpected.expected_file_for(test_path)
        if opts.parser is DeviceOutputParserType.EXP_MATCH and expected_file is None:
            raise FileNotFoundError(f"No expected-output file for {test_path}.")
        if (
            expected_file is not None
            and opts.parser is not DeviceOutputParserType.UNITY
        ):
            return DeviceOutputParserExpected(opts, expected_file, clock=clock)
        return DeviceOutputParserUnity(opts, clock=clock)

    def parse(self, connection: DeviceConnection) -> DeviceOutput:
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
        if frame.truncated:
            return DeviceOutput(frame.lines, DeviceOutputResult.FAIL)
        return self.all_lines_parser(list(frame.lines))

    def line_parser(self, line: bytes) -> str:
        """Parse a single output line."""
        return line.decode(errors="replace").rstrip("\r\n")

    def all_lines_parser(self, lines: list[str]) -> DeviceOutput:
        """Parse captured lines into a test output that cannot be judged."""
        return DeviceOutput(tuple(lines), DeviceOutputResult.UNVERIFIED)
