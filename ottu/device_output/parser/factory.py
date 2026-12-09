"""Selection of the parser that fits a test."""

from pathlib import Path
from time import monotonic

from ..opts import DeviceOutputOpts, DeviceOutputParserType
from .base import Clock, DeviceOutputParser
from .expected import DeviceOutputParserExpected
from .unity import DeviceOutputParserUnity


class DeviceOutputParserFactory:
    """Select the parser that fits a test."""

    @staticmethod
    def create(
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
        opts = opts if opts is not None else DeviceOutputOpts()
        expected_file = DeviceOutputParserExpected.expected_file_for(test_path)
        if opts.parser is DeviceOutputParserType.EXP_MATCH and expected_file is None:
            raise FileNotFoundError(
                f"No expected-output file for {test_path}: "
                f"expected {test_path.name}.exp next to it."
            )
        if (
            expected_file is not None
            and opts.parser is not DeviceOutputParserType.UNITY
        ):
            return DeviceOutputParserExpected(opts, expected_file, clock=clock)
        return DeviceOutputParserUnity(opts, clock=clock)
