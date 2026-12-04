"""Options for capturing and interpreting the output of a test."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .framing import DeviceOutputFrameOpts


class DeviceOutputParserType(str, Enum):
    AUTO = "auto"
    UNITY = "unity"
    EXP_MATCH = "exp-match"


@dataclass(frozen=True)
class DeviceOutputOpts:
    """Options for capturing and interpreting the output of a test."""

    parser: DeviceOutputParserType = DeviceOutputParserType.AUTO
    framed_output_opts: DeviceOutputFrameOpts | None = field(
        default_factory=DeviceOutputFrameOpts
    )
    idle_timeout: float = 60.0

    def target_build_args(self) -> list[str]:
        """Return the build defines for this output's framing options."""
        return DeviceOutputFrameOpts.target_build_args(self.framed_output_opts)
