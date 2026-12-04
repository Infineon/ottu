"""Parser for Unity test-run summaries."""

from __future__ import annotations

from re import compile as compile_regex

from ..opts import DeviceOutputParserType
from ..result import DeviceOutput, DeviceOutputResult
from .base import DeviceOutputParser


class DeviceOutputParserUnity(DeviceOutputParser):
    """Interpret Unity test-run summaries from device output."""

    _SUMMARY = compile_regex(
        r"\s*(\d+)\s+Tests?\s+(\d+)\s+Failures?\s+(\d+)\s+Ignored\s*"
    )

    def all_lines_parser(self, lines: list[str]) -> DeviceOutput:
        """Derive the result from the Unity summary line.

        Without a summary, output that was explicitly requested as Unity fails,
        while auto-detected output is unverified.
        """
        summaries = [
            match
            for line in lines
            if (match := self._SUMMARY.fullmatch(line)) is not None
        ]
        if not summaries:
            missing_summary = (
                DeviceOutputResult.FAIL
                if self.opts.parser is DeviceOutputParserType.UNITY
                else DeviceOutputResult.UNVERIFIED
            )
            return DeviceOutput(tuple(lines), missing_summary)
        result = (
            DeviceOutputResult.FAIL
            if int(summaries[-1].group(2)) > 0
            else DeviceOutputResult.PASS
        )
        return DeviceOutput(tuple(lines), result)
