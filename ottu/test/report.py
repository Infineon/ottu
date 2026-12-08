"""Lifecycle reports of tests, and the observers that follow them."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from multiprocessing import Process
from multiprocessing import Queue as create_queue
from queue import Empty
from typing import Protocol

from ottu.backend.result import BackendCmdOutput
from ottu.device import Device
from ottu.device_output import DeviceOutput, DeviceOutputResult
from ottu.errors import warn_observer_failed

from .path import TestPath


class TestResult(StrEnum):
    """Verdict of a finished test.

    ``FAIL`` and ``UNVERIFIED`` judge the output of the test on the device.
    ``ERROR`` means the test could not be run or observed, for example because
    a backend command failed or the device could not be reached.
    """

    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"
    ERROR = "ERROR"


_DEVICE_RESULTS = {
    DeviceOutputResult.PASS: TestResult.PASS,
    DeviceOutputResult.FAIL: TestResult.FAIL,
    DeviceOutputResult.UNVERIFIED: TestResult.UNVERIFIED,
}


@dataclass(frozen=True)
class TestErrorOutput:
    """Why a test could not be run or observed."""

    message: str

    @property
    def lines(self) -> tuple[str, ...]:
        """The message, as the only line of output."""
        return (self.message,)


@dataclass(frozen=True)
class TestOutput:
    """The output that decided a test, and the verdict taken from it.

    The source is a backend command output when a backend command stopped the
    test, a device output when the test ran on the device, and an error when
    the test could not be run or observed. The result is ``None`` while the
    source carries no verdict yet.
    """

    source: BackendCmdOutput | DeviceOutput | TestErrorOutput
    result: TestResult | None = None

    @classmethod
    def from_device(cls, output: DeviceOutput) -> "TestOutput":
        """Take the verdict from the output interpreted from the device."""
        result = _DEVICE_RESULTS[output.result] if output.result is not None else None
        return cls(output, result)

    @classmethod
    def from_backend(cls, output: BackendCmdOutput) -> "TestOutput":
        """Report the test as an error because a backend command did not succeed."""
        return cls(output, TestResult.ERROR)

    @classmethod
    def from_error(cls, message: str) -> "TestOutput":
        """Report the test as an error that kept it from being run or observed."""
        return cls(TestErrorOutput(message), TestResult.ERROR)

    @property
    def lines(self) -> tuple[str, ...]:
        """The captured output lines."""
        return self.source.lines

    @property
    def failed_command(self) -> str | None:
        """Name of the backend command that stopped the test, if one did."""
        if isinstance(self.source, BackendCmdOutput):
            return self.source.name
        return None


@dataclass(frozen=True)
class TestReport:
    """Lifecycle report of one resolved test path.

    The status is free text: ``connecting``, ``executing``, ``done`` or the
    status of the backend command that is running. The output is only set on
    the final report, and the verdict comes from it, so a test is finished
    once its output has a verdict.
    """

    test_path: TestPath
    status: str
    device: Device | None = None
    output: TestOutput | None = None

    @property
    def finished(self) -> bool:
        """Whether the test has finished, that is, its output has a verdict."""
        return self.result is not None

    @property
    def result(self) -> TestResult | None:
        """The verdict of the test, if its output has been interpreted."""
        return self.output.result if self.output is not None else None

    @property
    def failed_command(self) -> str | None:
        """Name of the backend command that stopped the test, if one did."""
        return self.output.failed_command if self.output is not None else None

    @property
    def passed(self) -> bool:
        """Whether the test finished with a passing result."""
        return self.result is TestResult.PASS


class _TestReportQueue(Protocol):
    def put(self, report: TestReport) -> None:
        """Add one report to the queue."""

    def get_nowait(self) -> TestReport:
        """Take one report from the queue, or raise ``queue.Empty``."""


class TestReportObserver(Protocol):
    """Observer notified when a test report changes status."""

    def report_changed(self, report: TestReport) -> None:
        """Handle one lifecycle report."""


class TestReportNotifier:
    """Fan one test report out to every observer.

    An observer that raises is reported with a warning and skipped, so that it
    can neither stop the test nor keep the other observers from the report.
    """

    def __init__(self, observers: Sequence[TestReportObserver] = ()) -> None:
        self._observers = tuple(observers)

    def notify(self, report: TestReport) -> None:
        """Hand the report to each observer in order."""
        for observer in self._observers:
            try:
                observer.report_changed(report)
            except Exception as error:
                warn_observer_failed(observer, error)


class QueueTestReportObserver:
    """Publish a child-process test report to a parent queue."""

    def __init__(self, event_queue: _TestReportQueue) -> None:
        self._event_queue = event_queue

    def report_changed(self, report: TestReport) -> None:
        """Queue one report from a parallel test execution."""
        self._event_queue.put(report)

    @property
    def event_queue(self) -> _TestReportQueue:
        """Return the queue this observer publishes to."""
        return self._event_queue


class QueueTestReportRelay:
    """Relay reports from parallel child processes to the final observers.
    The relay registers child processes, drains their test reports from
    the shared queue, and forwards them to a notifier."""

    def __init__(
        self,
        observers: Sequence[TestReportObserver] = (),
        *,
        event_queue: _TestReportQueue | None = None,
    ) -> None:
        self._event_queue = event_queue if event_queue is not None else create_queue()
        self._notifier = TestReportNotifier(observers)
        self._processes: list[Process] = []

    @property
    def event_queue(self) -> _TestReportQueue:
        """Return the queue shared with child processes."""
        return self._event_queue

    @property
    def processes_running(self) -> bool:
        """Return whether any registered process is still running."""
        return any(self._is_alive(process) for process in self._processes)

    @staticmethod
    def _is_alive(process: Process) -> bool:
        is_alive = getattr(process, "is_alive", None)
        return bool(is_alive and is_alive())

    def register_process(self, process: Process) -> None:
        """Register a process whose reports this relay will forward."""
        self._processes.append(process)

    def forward(self) -> list[TestReport]:
        """Drain queued reports, notify the final observers, and return them."""
        reports: list[TestReport] = []
        while True:
            try:
                report = self._event_queue.get_nowait()
            except Empty:
                return reports
            reports.append(report)
            self._notifier.notify(report)
