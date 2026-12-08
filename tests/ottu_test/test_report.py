"""Test report tests."""

import queue

import pytest
from ottu.backend.result import BackendCmdOutput, BackendCmdResult
from ottu.device_output import DeviceOutput, DeviceOutputResult
from ottu.errors import OttuWarning
from ottu.test import (
    QueueTestReportObserver,
    QueueTestReportRelay,
    TestOutput,
    TestPath,
    TestReport,
    TestReportNotifier,
    TestResult,
)


def make_report(status, result=None):
    return TestReport(
        TestPath("check.py", "check.py", None, "check.py"),
        status,
        output=TestOutput(DeviceOutput(()), result) if result is not None else None,
    )


def test_report_passes_only_with_passing_result():
    assert make_report("done", TestResult.PASS).passed
    assert not make_report("done", TestResult.FAIL).passed
    assert not make_report("done", TestResult.UNVERIFIED).passed


def test_report_without_result_has_not_passed():
    assert not make_report("executing").passed


def test_report_result_comes_from_its_output():
    assert make_report("done", TestResult.FAIL).result is TestResult.FAIL
    assert make_report("done", TestResult.UNVERIFIED).result is TestResult.UNVERIFIED


def test_report_has_no_result_before_it_has_output():
    assert make_report("executing").result is None


def test_report_is_finished_once_its_output_has_a_verdict():
    assert not make_report("executing").finished
    assert not make_report("building").finished
    assert make_report("done", TestResult.PASS).finished
    unjudged = TestReport(
        TestPath("check.py", "check.py", None, "check.py"),
        "done",
        output=TestOutput.from_device(DeviceOutput(("partial",))),
    )
    assert not unjudged.finished


def test_report_names_the_failed_command_of_its_output():
    backend = BackendCmdOutput("flash", (), BackendCmdResult.FAILURE, 1)
    report = TestReport(
        TestPath("check.py", "check.py", None, "check.py"),
        "done",
        output=TestOutput.from_backend(backend),
    )

    assert report.failed_command == "flash"
    assert make_report("executing").failed_command is None
    assert make_report("done", TestResult.PASS).failed_command is None


def test_report_has_no_result_while_its_output_is_not_judged():
    report = TestReport(
        TestPath("check.py", "check.py", None, "check.py"),
        "executing",
        output=TestOutput.from_device(DeviceOutput(("partial",))),
    )

    assert report.result is None
    assert not report.passed


def test_device_output_keeps_its_verdict_and_has_no_failed_command():
    output = TestOutput.from_device(DeviceOutput(("FAIL",), DeviceOutputResult.FAIL))

    assert output.result is TestResult.FAIL
    assert output.lines == ("FAIL",)
    assert output.failed_command is None


def test_backend_output_errors_the_test_and_names_the_command():
    output = TestOutput.from_backend(
        BackendCmdOutput("flash", ("no device",), BackendCmdResult.TIMEOUT, 1)
    )

    assert output.result is TestResult.ERROR
    assert output.lines == ("no device",)
    assert output.failed_command == "flash"


def test_error_output_carries_its_message_and_no_failed_command():
    output = TestOutput.from_error("Could not open the device: busy")

    assert output.result is TestResult.ERROR
    assert output.lines == ("Could not open the device: busy",)
    assert output.failed_command is None


class RecordingObserver:
    def __init__(self):
        self.reports = []

    def report_changed(self, report):
        self.reports.append(report)


def test_notifier_hands_each_report_to_every_observer_in_order():
    first, second = RecordingObserver(), RecordingObserver()
    building = make_report("building")
    flashing = make_report("programming")

    notifier = TestReportNotifier((first, second))
    notifier.notify(building)
    notifier.notify(flashing)

    assert first.reports == [building, flashing]
    assert second.reports == [building, flashing]


class FailingObserver:
    def report_changed(self, report):
        raise OSError("disk full")


def test_notifier_warns_about_a_failing_observer_and_keeps_going():
    before, after = RecordingObserver(), RecordingObserver()
    report = make_report("done")

    with pytest.warns(OttuWarning, match="FailingObserver failed.*OSError: disk full"):
        TestReportNotifier((before, FailingObserver(), after)).notify(report)

    assert before.reports == [report]
    assert after.reports == [report]


def test_notifier_without_observers_does_nothing():
    TestReportNotifier().notify(make_report("done"))


def test_queue_observer_publishes_the_report_unchanged():
    """The child queue observer forwards reports to the parent queue."""
    queued = []

    class FakeQueue:
        def put(self, report):
            queued.append(report)

    report = make_report("building")

    QueueTestReportObserver(FakeQueue()).report_changed(report)

    assert queued == [report]


def test_queue_relay_tracks_registered_processes():
    """The relay reports whether registered processes are running."""

    class FakeProcess:
        def __init__(self, running):
            self.running = running

        def is_alive(self):
            return self.running

    relay = QueueTestReportRelay()
    relay.register_process(FakeProcess(False))
    assert not relay.processes_running

    relay.register_process(FakeProcess(True))
    assert relay.processes_running


def test_queue_relay_forwards_queued_reports_to_observers():
    """The relay forwards labeled reports to final observers."""

    class FakeQueue:
        def __init__(self, report):
            self.report = report

        def get_nowait(self):
            if self.report is None:
                raise queue.Empty
            report = self.report
            self.report = None
            return report

    report = make_report("building")
    recording_observer = RecordingObserver()
    relay = QueueTestReportRelay(
        (recording_observer,),
        event_queue=FakeQueue(report),
    )

    assert relay.forward() == [report]
    assert recording_observer.reports == [report]
