"""Errors that stop a run before it starts because the user can fix its input.

Failures that happen while a test runs are never raised as these errors: they
are collected in the results of the run.
"""

from pathlib import Path


class OttuError(Exception):
    """Base of the errors that the command line reports without a traceback."""


class OttuConfigError(OttuError, ValueError):
    """A project, backend, device list or plan file is missing or invalid."""

    def __init__(self, message: str, path: str | Path | None = None) -> None:
        super().__init__(message if path is None else f"{path}: {message}")
        self.path = path


class OttuInputError(OttuError, ValueError):
    """A test, count, role, device or option given to a command is invalid."""


class InsufficientDevicesError(OttuInputError):
    """Too few available devices match the selectors of a suite."""


class DeviceNotFoundError(OttuError, LookupError):
    """A device that a run needs is not present."""
