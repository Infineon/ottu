"""Test report tests."""

import queue

from ottu.device_output import DeviceOutput, DeviceOutputResult
from ottu.test import (
    QueueTestReportObserver,
    QueueTestReportRelay,
    TestPath,
    TestReport,
    TestReportNotifier,
    TestStatus,
)


def make_report(status, result=None):
    return TestReport(
        TestPath("check.py", "check.py", None, "check.py"),
        status,
        output=DeviceOutput((), result) if result is not None else None,
    )


def test_report_passes_only_with_passing_result():
    assert make_report(TestStatus.DONE, DeviceOutputResult.PASS).passed
    assert not make_report(TestStatus.DONE, DeviceOutputResult.FAIL).passed
    assert not make_report(TestStatus.DONE, DeviceOutputResult.UNVERIFIED).passed


def test_report_without_result_has_not_passed():
    assert not make_report(TestStatus.EXECUTING).passed


def test_report_result_comes_from_its_output():
    assert (
        make_report(TestStatus.DONE, DeviceOutputResult.FAIL).result
        is DeviceOutputResult.FAIL
    )
    assert make_report(TestStatus.DONE, DeviceOutputResult.UNVERIFIED).result is (
        DeviceOutputResult.UNVERIFIED
    )


def test_report_has_no_result_before_it_has_output():
    assert make_report(TestStatus.EXECUTING).result is None


def test_report_has_no_result_while_its_output_is_not_judged():
    report = TestReport(
        TestPath("check.py", "check.py", None, "check.py"),
        TestStatus.EXECUTING,
        output=DeviceOutput(("partial",)),
    )

    assert report.result is None
    assert not report.passed


class RecordingObserver:
    def __init__(self):
        self.reports = []

    def report_changed(self, report):
        self.reports.append(report)


def test_notifier_hands_each_report_to_every_observer_in_order():
    first, second = RecordingObserver(), RecordingObserver()
    building = make_report(TestStatus.BUILDING)
    flashing = make_report(TestStatus.FLASHING)

    notifier = TestReportNotifier((first, second))
    notifier.notify(building)
    notifier.notify(flashing)

    assert first.reports == [building, flashing]
    assert second.reports == [building, flashing]


def test_notifier_without_observers_does_nothing():
    TestReportNotifier().notify(make_report(TestStatus.DONE))


def test_queue_observer_publishes_the_report_unchanged():
    """The child queue observer forwards reports to the parent queue."""
    queued = []

    class FakeQueue:
        def put(self, report):
            queued.append(report)

    report = make_report(TestStatus.BUILDING)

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

    report = make_report(TestStatus.BUILDING)
    recording_observer = RecordingObserver()
    relay = QueueTestReportRelay(
        (recording_observer,),
        event_queue=FakeQueue(report),
    )

    assert relay.forward() == [report]
    assert recording_observer.reports == [report]
