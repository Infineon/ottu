"""Test execution and option tests."""

from pathlib import Path
from re import compile as compile_regex

import pytest
from ottu.backend.backend import Backend, BackendCmd
from ottu.backend.result import BackendCmdOutput, BackendCmdResult
from ottu.device import Device, DeviceAccessSerial, DeviceInput
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputFrameOpts,
    DeviceOutputOpts,
    DeviceOutputParser,
    DeviceOutputParserFactory,
    DeviceOutputParserType,
    DeviceOutputResult,
)
from ottu.errors import OttuInputError, OttuWarning
from ottu.test import TestOutput, TestPath, TestResult
from ottu.test.test import Test, TestOpts


def successful_backend_command(command, *_args, **_kwargs):
    return BackendCmdOutput(command.name, (), BackendCmdResult.SUCCESS, 0)


@pytest.mark.parametrize("retries", [-1, True, "1", 1.5])
def test_test_run_rejects_invalid_retries(tmp_path, retries):
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})

    with pytest.raises(ValueError, match="retries must be a non-negative integer"):
        Test(test_path, device=Device(), backend=backend).run(retries=retries)


def test_test_run_requires_a_backend(tmp_path):
    """A test cannot run without an assigned backend."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")

    with pytest.raises(ValueError, match="backend is required"):
        Test(test_path).run()


def test_test_run_requires_a_device(tmp_path):
    """A test cannot run before a device has been assigned to it."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})

    with pytest.raises(ValueError, match="device is required"):
        Test(test_path, backend=backend).run()


def test_test_run_invokes_assigned_backend(monkeypatch, tmp_path):
    """A test delegates execution to its assigned backend."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program {device}"}})
    calls = []

    def run_backend(command, test_path, device, **kwargs):
        calls.append((test_path, device, kwargs))
        return successful_backend_command(command)

    monkeypatch.setattr(
        DeviceAccessSerial,
        "connect",
        lambda self, device: type(
            "Connection",
            (),
            {
                "readline": lambda self: b"",
                "close": lambda self: None,
            },
        )(),
    )

    monkeypatch.setattr(BackendCmd, "run", run_backend)

    test = Test(
        test_path,
        device=Device.from_input(DeviceInput(name="board-1", address="/dev/ttyUSB0")),
        backend=backend,
    )
    test.run()

    assert len(calls) == 1
    called_test_path, device, kwargs = calls[0]
    assert called_test_path == test_path.absolute_path
    assert device == test.device
    assert kwargs["defines"][0] == "OTTU_FRAMED_OUTPUT_ENABLED=1"
    assert set(kwargs) == {"defines", "define_prefix"}
    assert test.device.name == "board-1"


def test_test_display_name_uses_working_directory_relative_path(tmp_path):
    test_path = TestPath(
        tmp_path / "tests" / "check.py",
        Path("tests/check.py"),
        None,
        "check.py",
    )

    from ottu.cli.output import CliOutput

    assert CliOutput._test_name(test_path) == "check.py"


def test_test_run_finishes_when_an_observer_fails(monkeypatch, tmp_path):
    """A failing observer neither stops the test nor hides its result."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    monkeypatch.setattr(BackendCmd, "run", successful_backend_command)
    seen = []

    class Failing:
        def report_changed(self, report):
            raise OSError("disk full")

    class Recording:
        def report_changed(self, report):
            seen.append(report.status)

    with pytest.warns(OttuWarning, match="Failing failed and was ignored"):
        output = Test(
            test_path,
            device=Device(),
            backend=backend,
            observers=(Failing(), Recording()),
        ).run()

    assert output.result is TestResult.PASS
    assert seen == ["connecting", "program", "done"]


def test_test_run_reports_an_unexpected_exception_as_an_error(monkeypatch, tmp_path):
    """An exception of the host is a result of the test, not a crash of the run."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program {device}"}})
    events = []
    closed = []

    class Observer:
        def report_changed(self, report):
            events.append(report)

    class Connection:
        def close(self):
            closed.append(True)

    def fail_backend(_backend, _test_path, _device, **_kwargs):
        raise RuntimeError("backend failed")

    monkeypatch.setattr(
        DeviceAccessSerial, "connect", lambda self, config: Connection()
    )
    monkeypatch.setattr(BackendCmd, "run", fail_backend)

    output = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
        observers=(Observer(),),
    ).run()

    assert output == TestOutput.from_error("RuntimeError: backend failed")
    assert closed == [True]
    assert [event.status for event in events] == ["connecting", "program", "done"]
    assert events[-1].output == output


def test_test_run_returns_device_reported_failure(monkeypatch, tmp_path):
    """A failure parsed from device output becomes a failed test report."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})

    monkeypatch.setattr(
        DeviceAccessSerial,
        "connect",
        lambda self, device: type("Connection", (), {"close": lambda self: None})(),
    )
    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    class Output:
        def parse(self, connection):
            return DeviceOutput(("FAIL",), DeviceOutputResult.FAIL)

    monkeypatch.setattr(DeviceOutputParser, "parse", Output().parse)

    output = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
    ).run()

    assert output.result is TestResult.FAIL
    assert output == TestOutput.from_device(
        DeviceOutput(("FAIL",), DeviceOutputResult.FAIL)
    )
    assert output.failed_command is None


def test_test_run_retries_failures_and_errors_but_returns_the_final_result(
    monkeypatch, tmp_path
):
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    outputs = iter(
        (
            TestOutput.from_device(DeviceOutput(("FAIL",), DeviceOutputResult.FAIL)),
            TestOutput.from_error("transient device error"),
            TestOutput.from_device(DeviceOutput(("PASS",), DeviceOutputResult.PASS)),
        )
    )
    calls = []

    def execute(self, *_args):
        calls.append(self)
        return next(outputs)

    monkeypatch.setattr(Test, "_execute", execute)
    output = Test(test_path, device=Device(), backend=backend).run(retries=2)

    assert output.result is TestResult.PASS
    assert len(calls) == 3


def test_test_run_does_not_retry_unverified_output(monkeypatch, tmp_path):
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    calls = []

    def execute(*_args):
        calls.append(None)
        return TestOutput.from_device(DeviceOutput((), DeviceOutputResult.UNVERIFIED))

    monkeypatch.setattr(Test, "_execute", execute)
    output = Test(test_path, device=Device(), backend=backend).run(retries=2)

    assert output.result is TestResult.UNVERIFIED
    assert len(calls) == 1


def test_test_run_notifies_observer_of_final_status(monkeypatch, tmp_path):
    """Test execution emits a final pass or fail event to observers."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    events = []

    class Observer:
        def report_changed(self, report):
            events.append(report)

    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    Test(test_path, device=Device(), backend=backend, observers=(Observer(),)).run()

    assert [(event.test_path.file_name, event.status) for event in events] == [
        ("check.py", "connecting"),
        ("check.py", "program"),
        ("check.py", "done"),
    ]
    assert [event.result for event in events] == [
        None,
        None,
        TestResult.PASS,
    ]


@pytest.mark.parametrize("result", [BackendCmdResult.FAILURE, BackendCmdResult.TIMEOUT])
def test_test_run_reports_command_status_and_stops_after_failure(
    monkeypatch, tmp_path, result
):
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping(
        {
            "compile": {"command": "compile-tool", "status": "Compiling test"},
            "prepare": {"command": "prepare-tool", "status": "Preparing device"},
        }
    )
    commands = []
    events = []

    class Observer:
        def report_changed(self, report):
            events.append(report)

    def run_command(command, *_args, **_kwargs):
        commands.append(command.name)
        return BackendCmdOutput(
            command.name,
            ("compiler error",),
            result,
            1,
        )

    monkeypatch.setattr(BackendCmd, "run", run_command)
    output = Test(
        test_path,
        device=Device(),
        backend=backend,
        observers=(Observer(),),
    ).run()

    assert commands == ["compile"]
    assert [event.status for event in events] == [
        "connecting",
        "Compiling test",
        "done",
    ]
    assert output.result is TestResult.ERROR
    assert output == TestOutput.from_backend(
        BackendCmdOutput("compile", ("compiler error",), result, 1)
    )
    assert output.failed_command == "compile"


def test_test_run_reports_an_error_when_the_device_cannot_be_opened(
    monkeypatch, tmp_path
):
    """A busy or missing port is an error result, not an exception."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    events = []

    class Observer:
        def report_changed(self, report):
            events.append(report)

    def refuse(self, config):
        raise OSError("port busy")

    monkeypatch.setattr(DeviceAccessSerial, "connect", refuse)

    output = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
        observers=(Observer(),),
    ).run()

    assert output == TestOutput.from_error("Could not open the device: port busy")
    assert [event.status for event in events] == ["connecting", "done"]
    assert events[-1].result is TestResult.ERROR


def test_test_run_reports_an_error_when_the_device_connection_is_lost(
    monkeypatch, tmp_path
):
    """A device that vanishes while its output is read is an error result."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    closed = []

    class Connection:
        def readline(self):
            raise OSError("device disconnected")

        def close(self):
            closed.append(True)

    monkeypatch.setattr(
        DeviceAccessSerial, "connect", lambda self, config: Connection()
    )
    monkeypatch.setattr(BackendCmd, "run", successful_backend_command)

    output = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
    ).run()

    assert output == TestOutput.from_error(
        "Lost the connection to the device: device disconnected"
    )
    assert closed == [True]


def test_test_run_reads_output_after_backend(monkeypatch, tmp_path):
    """Test execution reads device output after backend execution."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    events = []
    statuses = []

    class Output:
        def parse(self, connection):
            events.append(connection)
            return DeviceOutput(("PASS",), DeviceOutputResult.PASS)

    monkeypatch.setattr(DeviceOutputParser, "parse", Output().parse)

    class Observer:
        def report_changed(self, report):
            statuses.append(report.status)

    monkeypatch.setattr(
        DeviceAccessSerial,
        "connect",
        lambda self, device: type("Connection", (), {"close": lambda self: None})(),
    )

    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    output = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
        observers=(Observer(),),
    ).run()

    assert len(events) == 1
    assert events[0] is not None
    assert output == TestOutput.from_device(
        DeviceOutput(("PASS",), DeviceOutputResult.PASS)
    )
    assert output.result is TestResult.PASS
    assert statuses == ["connecting", "program", "executing", "done"]


def test_test_run_uses_expected_output_file(monkeypatch, tmp_path):
    """A sibling .exp file selects expected-output parsing for the test."""
    test_file = tmp_path / "check.py"
    test_file.touch()
    (tmp_path / "check.py.exp").write_text("ready\nPASS\n", encoding="utf-8")
    test_path = TestPath(test_file, test_file, None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    lines = iter((b"ready\n", b"PASS\n", b""))

    monkeypatch.setattr(
        DeviceAccessSerial,
        "connect",
        lambda self, device: type(
            "Connection",
            (),
            {
                "readline": lambda self: next(lines, b""),
                "close": lambda self: None,
            },
        )(),
    )
    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    output = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
    ).run()

    assert output == TestOutput.from_device(
        DeviceOutput(("ready\n", "PASS\n"), DeviceOutputResult.PASS)
    )


@pytest.mark.parametrize(
    ("lines", "result"),
    [
        ([b"6 Tests 0 Failures 0 Ignored\n", b"OK\n"], TestResult.PASS),
        ([b"6 Tests 1 Failures 0 Ignored\n", b"FAIL\n"], TestResult.FAIL),
        ([b"ready\n"], TestResult.UNVERIFIED),
        ([], TestResult.UNVERIFIED),
    ],
)
def test_test_run_detects_unity_output_without_expected_file(
    monkeypatch, tmp_path, lines, result
):
    """Without an .exp file, output is checked as Unity or left unverified."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    serial_lines = iter(lines)

    monkeypatch.setattr(
        DeviceAccessSerial,
        "connect",
        lambda self, device: type(
            "Connection",
            (),
            {
                "readline": lambda self: next(serial_lines, b""),
                "close": lambda self: None,
            },
        )(),
    )
    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    output = Test(
        test_path,
        options=TestOpts(output=DeviceOutputOpts(idle_timeout=0)),
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
    ).run()

    assert output.result is result


def test_test_run_without_connection_passes(monkeypatch, tmp_path):
    """A run with no output to check passes."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    output = Test(test_path, device=Device(), backend=backend).run()

    assert output == TestOutput.from_device(DeviceOutput((), DeviceOutputResult.PASS))
    assert output.result is TestResult.PASS


def test_test_run_parses_with_the_tests_own_output_options(monkeypatch, tmp_path):
    """The parser gets the same options whose token the target build uses."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    parser_opts = []
    create = DeviceOutputParserFactory.create

    def spy(path, opts=None, **kwargs):
        parser_opts.append(opts)
        return create(path, opts, **kwargs)

    monkeypatch.setattr(DeviceOutputParserFactory, "create", spy)
    monkeypatch.setattr(
        DeviceOutputParser,
        "parse",
        lambda self, connection: DeviceOutput(("PASS",), DeviceOutputResult.PASS),
    )
    monkeypatch.setattr(
        DeviceAccessSerial,
        "connect",
        lambda self, device: type("Connection", (), {"close": lambda self: None})(),
    )
    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )
    test = Test(
        test_path,
        device=Device.from_input(DeviceInput(address="/dev/ttyUSB0")),
        backend=backend,
    )

    test.run()

    assert len(parser_opts) == 1
    assert parser_opts[0] is test.options.output
    assert test.options.output.framed_output_opts.token is not None


def test_test_run_creates_the_parser_before_the_backend_runs(monkeypatch, tmp_path):
    """The parser's options must exist before the build, which needs them."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    events = []
    create = DeviceOutputParserFactory.create

    def spy(path, opts=None, **kwargs):
        events.append("parser")
        return create(path, opts, **kwargs)

    monkeypatch.setattr(DeviceOutputParserFactory, "create", spy)
    monkeypatch.setattr(
        BackendCmd,
        "run",
        lambda command, *_args, **_kwargs: (
            events.append("backend") or successful_backend_command(command)
        ),
    )

    Test(test_path, device=Device(), backend=backend).run()

    assert events == ["parser", "backend"]


def exp_match_test(tmp_path, *, with_file):
    test_file = tmp_path / "check.py"
    if with_file:
        (tmp_path / "check.py.exp").write_text("PASS\n")
    options = TestOpts(output=DeviceOutputOpts(parser=DeviceOutputParserType.EXP_MATCH))
    return Test(TestPath(test_file, test_file, None, "check.py"), options=options)


def test_validate_accepts_the_default_options(tmp_path):
    test_file = tmp_path / "check.py"

    Test(TestPath(test_file, test_file, None, "check.py")).validate()


def test_validate_accepts_an_expected_output_match_with_its_file(tmp_path):
    exp_match_test(tmp_path, with_file=True).validate()


def test_validate_rejects_an_expected_output_match_without_its_file(tmp_path):
    with pytest.raises(OttuInputError) as error:
        exp_match_test(tmp_path, with_file=False).validate()

    assert str(error.value) == (
        f"Test 'check.py': No expected-output file for {tmp_path / 'check.py'}: "
        "expected check.py.exp next to it."
    )


def test_validate_accepts_plain_text_custom_markers(tmp_path):
    test_file = tmp_path / "check.py"
    frame = DeviceOutputFrameOpts(
        begin_marker=compile_regex(r"\s*<<< begin >>>\s*"),
        end_marker=compile_regex(r"\s*<<< end >>>\s*"),
    )
    options = TestOpts(output=DeviceOutputOpts(framed_output_opts=frame))

    Test(TestPath(test_file, test_file, None, "check.py"), options=options).validate()


def test_validate_rejects_markers_that_cannot_become_build_definitions(tmp_path):
    test_file = tmp_path / "check.py"
    frame = DeviceOutputFrameOpts(begin_marker=compile_regex(r"=== \w+ ==="))
    options = TestOpts(output=DeviceOutputOpts(framed_output_opts=frame))

    with pytest.raises(OttuInputError) as error:
        Test(
            TestPath(test_file, test_file, None, "check.py"), options=options
        ).validate()

    assert str(error.value) == (
        r"Test 'check.py': Marker pattern is not plain text: === \w+ ===. "
        "Custom markers must be plain text, because they are passed to the "
        "build as definitions."
    )


def test_test_run_fails_before_building_when_no_parser_can_be_created(
    monkeypatch, tmp_path
):
    """An explicit expected-output match without a file fails before the build."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    built = []
    events = []

    class Observer:
        def report_changed(self, report):
            events.append(report.status)

    monkeypatch.setattr(
        BackendCmd,
        "run",
        lambda command, *_args, **_kwargs: (
            built.append(True) or successful_backend_command(command)
        ),
    )
    options = TestOpts(output=DeviceOutputOpts(parser=DeviceOutputParserType.EXP_MATCH))

    output = Test(
        test_path,
        options=options,
        device=Device(),
        backend=backend,
        observers=(Observer(),),
    ).run()

    assert output.result is TestResult.ERROR
    assert output.lines[0].startswith("FileNotFoundError: No expected-output file")
    assert built == []
    assert events == ["done"]


def test_test_run_passes_the_parsers_build_defines_to_the_backend(
    monkeypatch, tmp_path
):
    """The build gets the token the parser will verify the output against."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})
    calls = []
    parsers = []
    create = DeviceOutputParserFactory.create

    def spy(path, opts=None, **kwargs):
        parser = create(path, opts, **kwargs)
        parsers.append(parser)
        return parser

    monkeypatch.setattr(DeviceOutputParserFactory, "create", spy)
    monkeypatch.setattr(
        BackendCmd,
        "run",
        lambda command, *_args, **kwargs: (
            calls.append(kwargs) or successful_backend_command(command)
        ),
    )

    Test(test_path, device=Device(), backend=backend).run()

    token = parsers[0].opts.framed_output_opts.token
    assert calls[0]["defines"] == [
        "OTTU_FRAMED_OUTPUT_ENABLED=1",
        f"OTTU_TEST_FRAME_TOKEN={token}",
    ]


def test_test_run_skips_output_for_name_only_device(monkeypatch, tmp_path):
    """Name-only devices do not attempt a serial connection."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    backend = Backend.from_mapping({"program": {"command": "echo program"}})

    class Output:
        def parse(self, connection):
            raise AssertionError("serial output should not run")

    monkeypatch.setattr(DeviceOutputParser, "parse", Output().parse)

    monkeypatch.setattr(
        BackendCmd,
        "run",
        successful_backend_command,
    )

    Test(test_path, device=Device(name="board"), backend=backend).run()


def test_test_opts_validates_role():
    """TestOpts stores a valid role value."""
    options = TestOpts(role="client")

    assert options == TestOpts(role="client")


@pytest.mark.parametrize(
    "options",
    [
        {"role": ""},
        {"role": "   "},
    ],
)
def test_test_opts_rejects_invalid_values(options):
    """TestOpts rejects empty roles."""
    with pytest.raises(ValueError):
        TestOpts(**options)


def test_test_accepts_explicit_options(tmp_path):
    """Test stores an explicit TestOpts object."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")
    options = TestOpts(role="client")

    test = Test(test_path, options=options)

    assert test.options is options
    assert test.options.role == "client"


def test_test_stores_device_requirement(tmp_path):
    """Test stores its device requirement independently from execution options."""
    test_path = TestPath(tmp_path / "check.py", tmp_path / "check.py", None, "check.py")

    test = Test(
        test_path, device=Device.from_input(DeviceInput(address="/dev/ttyUSB0"))
    )

    assert test.device == Device.from_input(DeviceInput(address="/dev/ttyUSB0"))
    assert test.options == TestOpts()
