from dataclasses import dataclass, field

from ottu.backend.backend import Backend
from ottu.backend.result import BackendCmdOutput, BackendCmdResult
from ottu.device import Device
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputOpts,
    DeviceOutputParser,
    DeviceOutputParserFactory,
    DeviceOutputResult,
)
from ottu.errors import OttuInputError

from .path import TestPath
from .report import (
    TestOutput,
    TestReport,
    TestReportNotifier,
    TestReportObserver,
    TestResult,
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

    def validate(self) -> None:
        """Reject output options that would make this test an error, before any runs.

        An expected-output file that the parser requires but is missing, and
        framing markers that cannot become build definitions, would otherwise
        only show as an ``ERROR`` result of every test that uses them.
        """
        name = self.test_path.file_name
        try:
            parser = DeviceOutputParserFactory.create(
                self.test_path.absolute_path, self.options.output
            )
        except FileNotFoundError as error:
            raise OttuInputError(f"Test '{name}': {error}") from error
        try:
            parser.opts.target_build_args()
        except ValueError as error:
            raise OttuInputError(
                f"Test '{name}': {error}. Custom markers must be plain text, "
                "because they are passed to the build as definitions."
            ) from error

    def run(self, *, retries: int = 0) -> TestOutput:
        """Run one resolved test, report it as done, and return its output.

        A test never raises once it can run: anything that goes wrong is
        reported as an ``ERROR`` result with its cause, so that the other
        tests still run. A failed or errored attempt is repeated up to
        ``retries`` additional times.
        """
        if type(retries) is not int or retries < 0:
            raise ValueError("Test retries must be a non-negative integer.")
        if self.backend is None:
            raise ValueError("Test backend is required.")
        device = self.device
        if device is None:
            raise ValueError("Test device is required.")

        for attempt in range(retries + 1):
            try:
                output = self._execute(self.backend, device)
            except Exception as error:
                output = TestOutput.from_error(f"{type(error).__name__}: {error}")
            if output.result not in (TestResult.FAIL, TestResult.ERROR):
                break
            if attempt < retries:
                self._notify("retrying")
        return self._finish(output)

    def _execute(self, backend: Backend, device: Device) -> TestOutput:
        """Connect, run the backend and read the device; return the output."""
        parser = DeviceOutputParserFactory.create(
            self.test_path.absolute_path,
            self.options.output,
        )
        self._notify("connecting")
        try:
            connection = device.connect()
        except OSError as error:
            return TestOutput.from_error(f"Could not open the device: {error}")
        try:
            backend_output = self._run_backend(backend, parser, device)
            if (
                backend_output is not None
                and backend_output.result is not BackendCmdResult.SUCCESS
            ):
                return TestOutput.from_backend(backend_output)
            if connection is None:
                return TestOutput.from_device(DeviceOutput((), DeviceOutputResult.PASS))
            self._notify("executing")
            try:
                return TestOutput.from_device(parser.parse(connection))
            except OSError as error:
                return TestOutput.from_error(
                    f"Lost the connection to the device: {error}"
                )
        finally:
            if connection is not None:
                connection.close()

    def _finish(self, output: TestOutput) -> TestOutput:
        """Report the test as done with its output, and return the output."""
        self._notify("done", output=output)
        return output

    def _run_backend(
        self,
        backend: Backend,
        parser: DeviceOutputParser,
        device: Device,
    ) -> BackendCmdOutput | None:
        """Run backend commands until one fails; return the last output, if any."""
        command_output = None
        for command in backend:
            self._notify(command.status)
            command_output = command.run(
                self.test_path.absolute_path,
                device,
                defines=parser.opts.target_build_args(),
                define_prefix=backend.define_prefix,
            )
            if command_output.result is not BackendCmdResult.SUCCESS:
                break
        return command_output

    def _notify(
        self,
        status: str,
        *,
        output: TestOutput | None = None,
    ) -> TestReport:
        """Report a status change of this test to its observers."""
        report = TestReport(
            self.test_path,
            status,
            device=self.device,
            output=output,
        )
        self.notifier.notify(report)
        return report
