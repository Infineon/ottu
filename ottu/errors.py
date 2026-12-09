"""Errors that stop a run before it starts because the user can fix its input.

Failures that happen while a test runs are never raised as these errors: they
are collected in the results of the run. An observer that fails is reported as
an ``OttuWarning`` and never stops the run.
"""

import warnings
from pathlib import Path


class OttuWarning(UserWarning):
    """A problem that does not stop the run, for example an observer that failed."""


def warn_observer_failed(observer: object, error: Exception) -> None:
    """Report an observer that raised, so that the run can go on without it."""
    warnings.warn(
        f"{type(observer).__name__} failed and was ignored: "
        f"{type(error).__name__}: {error}",
        OttuWarning,
        stacklevel=2,
    )


class OttuError(Exception):
    """Base of the errors that the command line reports without a traceback."""


class OttuConfigError(OttuError, ValueError):
    """A project, backend, device list or plan file is missing or invalid."""

    def __init__(self, message: str, path: str | Path | None = None) -> None:
        super().__init__(message if path is None else f"{path}: {message}")
        self.message = message
        self.path = path

    def with_path(self, path: str | Path | None) -> "OttuConfigError":
        """Return this error naming the file it comes from, if it names none yet.

        A value is often checked far from the file it was read from, by code
        that cannot know the file; the caller that does adds it here.
        """
        if path is None or self.path is not None:
            return self
        return OttuConfigError(self.message, path)


class OttuInputError(OttuError, ValueError):
    """A test, count, role, device or option given to a command is invalid."""


class InsufficientDevicesError(OttuInputError):
    """Too few available devices match the selectors of a suite."""


class DeviceNotFoundError(OttuError, LookupError):
    """A device that a run needs is not present."""
