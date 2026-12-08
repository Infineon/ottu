"""Reports of the suites that run tests."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from ottu.device import Device
from ottu.errors import warn_observer_failed
from ottu.test import TestPath


@dataclass(frozen=True)
class SuiteReport:
    """Description of a suite about to run, with its devices already acquired."""

    name: str | None
    devices: tuple[Device, ...]
    test_paths: tuple[TestPath, ...]


@runtime_checkable
class SuiteReportObserver(Protocol):
    """Observer notified when a suite starts, after its devices are acquired."""

    def suite_started(self, report: SuiteReport) -> None:
        """Handle the start of a suite."""


@runtime_checkable
class SuiteSkipObserver(Protocol):
    """Observer notified when a suite is skipped before it starts."""

    def suite_skipped(self, name: str) -> None:
        """Handle a skipped suite."""


class SuiteReportNotifier:
    """Fan a suite report out to the observers that follow suite events."""

    def __init__(self, observers: Sequence[object] = ()) -> None:
        self._observers = tuple(
            observer
            for observer in observers
            if isinstance(observer, SuiteReportObserver)
        )

    def notify(self, report: SuiteReport) -> None:
        """Hand the suite report to each interested observer in order.

        An observer that raises is reported with a warning and skipped.
        """
        for observer in self._observers:
            try:
                observer.suite_started(report)
            except Exception as error:
                warn_observer_failed(observer, error)


class SuiteSkipNotifier:
    """Notify observers interested in suites skipped before they start."""

    def __init__(self, observers: Sequence[object] = ()) -> None:
        self._observers = tuple(
            observer
            for observer in observers
            if isinstance(observer, SuiteSkipObserver)
        )

    def notify(self, name: str) -> None:
        """Notify interested observers in order.

        An observer that raises is reported with a warning and skipped.
        """
        for observer in self._observers:
            try:
                observer.suite_skipped(name)
            except Exception as error:
                warn_observer_failed(observer, error)
