"""Parser that compares output with an expected-output file."""

from collections.abc import Sequence
from dataclasses import dataclass
from difflib import unified_diff
from pathlib import Path

from ..framing import DeviceOutputFrame, DeviceOutputFrameOpts
from ..result import DeviceOutput, DeviceOutputResult
from .base import DeviceOutputParser


@dataclass(frozen=True)
class DeviceOutputParserExpected(DeviceOutputParser):
    """Compare captured output with an expected-output file."""

    expected_output_path: Path

    @staticmethod
    def expected_file_for(test_path: Path) -> Path | None:
        """Return the .exp file that sits next to a test, or None if absent."""
        expected_file = test_path.with_name(f"{test_path.name}.exp")
        return expected_file if expected_file.is_file() else None

    def line_parser(self, line: bytes) -> str:
        """Decode output without removing its line ending."""
        return line.decode(errors="replace")

    @staticmethod
    def expected_lines(
        expected_output_path: Path, frame_opts: DeviceOutputFrameOpts | None
    ) -> tuple[str, ...]:
        """Read the lines of an expected-output file, framed like device output."""
        expected_frame = DeviceOutputFrame(frame_opts)
        with expected_output_path.open(newline="") as expected_output:
            for line in expected_output.read().splitlines(keepends=True):
                expected_frame.feed(line)
        return expected_frame.lines

    @staticmethod
    def diff(expected: Sequence[str], actual: Sequence[str]) -> tuple[str, ...]:
        """Return the unified diff from the expected to the actual lines.

        Line endings are dropped for display, but a carriage return is kept
        visible so that line-ending differences do not look like equal lines.
        """

        def display(line: str) -> str:
            return line.removesuffix("\n").replace("\r", "\\r")

        return tuple(
            unified_diff(
                [display(line) for line in expected],
                [display(line) for line in actual],
                "expected",
                "actual",
                lineterm="",
            )
        )

    def all_lines_parser(self, lines: list[str]) -> DeviceOutput:
        """Pass only when captured lines match the expected-output lines."""
        output_lines = tuple(lines)
        expected = self.expected_lines(
            self.expected_output_path, self.opts.framed_output_opts
        )
        result = (
            DeviceOutputResult.PASS
            if output_lines == expected
            else DeviceOutputResult.FAIL
        )
        return DeviceOutput(output_lines, result)
