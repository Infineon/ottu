from dataclasses import dataclass, field

from ottu.backend.backend import Backend
from ottu.backend.result import BackendCmdResult
from ottu.device import Device
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputOpts,
    DeviceOutputParserFactory,
    DeviceOutputResult,
)

from .path import TestPath
from .report import (
    TestOutput,
    TestReport,
    TestReportNotifier,
    TestReportObserver,
    TestStatus,
)


@dataclass(frozen=True)
class TestOpts:
    """Execution options associated with one test."""

    role: str | None = None
    output: DeviceOutputOpts = field(default_factory=DeviceOutputOpts)

    def __post_init__(self) -> None:
        self._validate_role(self.role)

    @staticmethod
    def _validate_role(role: str | None) -> None:
        """Reject empty or whitespace-only role names."""
        if role is not None and not role.strip():
            raise ValueError("Role must not be empty.")


@dataclass
class Test:
    test_path: TestPath
    options: TestOpts = field(default_factory=TestOpts)
    device: Device | None = None
    backend: Backend | None = None
    observers: tuple[TestReportObserver, ...] = ()
    notifier: TestReportNotifier = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.notifier = TestReportNotifier(self.observers)

    def run(self) -> TestReport:
        """Run one resolved test and return its report."""
        if self.backend is None:
            raise ValueError("Test backend is required.")
        device = self.device
        if device is None:
            raise ValueError("Test device is required.")

        parser = DeviceOutputParserFactory.create(
            self.test_path.absolute_path,
            self.options.output,
        )
        self._notify(TestStatus.CONNECTING)
        connection = device.connect()
        output: TestOutput | None = None
        try:
            for command in self.backend:
                self._notify(TestStatus.BACKEND, message=command.status)
                command_output = command.run(
                    self.test_path.absolute_path,
                    device,
                    defines=parser.opts.target_build_args(),
                    define_prefix=self.backend.define_prefix,
                )
                if command_output.result is not BackendCmdResult.SUCCESS:
                    output = TestOutput.from_backend(command_output)
                    break
            if output is None and connection is not None:
                self._notify(TestStatus.EXECUTING)
                output = TestOutput.from_device(parser.parse(connection))
        finally:
            if connection is not None:
                connection.close()
        if output is None:
            output = TestOutput.from_device(DeviceOutput((), DeviceOutputResult.PASS))
        return self._notify(TestStatus.DONE, output=output)

    def _notify(
        self,
        status: TestStatus,
        *,
        output: TestOutput | None = None,
        message: str | None = None,
    ) -> TestReport:
        """Report a status change of this test to its observers."""
        report = TestReport(
            self.test_path,
            status,
            device=self.device,
            output=output,
            message=message,
        )
        self.notifier.notify(report)
        return report
