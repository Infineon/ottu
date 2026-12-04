"""Verdict of a test and the output it is interpreted from."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DeviceOutputResult(str, Enum):
    """
    Verdict of a finished test.
    """

    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"


@dataclass(frozen=True)
class DeviceOutput:
    """
    Captured output and the result interpreted from it.

    The result is ``None`` while no verdict exists yet, and ``UNVERIFIED`` when
    the output was read but could not be judged.
    """

    lines: tuple[str, ...]
    result: DeviceOutputResult | None = None
