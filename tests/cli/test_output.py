"""Tests for CLI test-report reporting."""

from io import StringIO
from pathlib import Path

from ottu.backend.result import BackendCmdOutput, BackendCmdResult
from ottu.cli.output import CliOutput
from ottu.device import Device, DeviceInput
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputParserExpected,
    DeviceOutputResult,
)
from ottu.suite.report import SuiteReport
from ottu.test import TestOutput, TestPath, TestReport, TestResult
from ottu.test.test import Test
from rich.console import Console
from rich.text import Text


def make_test(name, device=None):
    path = Path(name)
    return Test(TestPath(path, path, None, path.name), device=device)


def make_report(name, result, device=None):
    test = make_test(name, device)
    return TestReport(
        test.test_path,
        "done",
        device=test.device,
        output=TestOutput(DeviceOutput(()), result),
    )


def test_test_report_prints_pass(capsys):
    CliOutput.report(make_report("check.py", TestResult.PASS))

    output = capsys.readouterr().out
    assert "check.py" in output
    assert "PASS" in output


def test_test_report_prints_fail(capsys):
    CliOutput.report(make_report("check.py", TestResult.FAIL))

    output = capsys.readouterr().out
    assert "check.py" in output
    assert "FAIL" in output
    assert "FAIL (" not in output


def test_test_report_prints_the_backend_command_that_failed(capsys):
    test = make_test("check.py")
    backend_output = BackendCmdOutput("flash", ("error",), BackendCmdResult.FAILURE, 1)
    report = TestReport(
        test.test_path,
        "done",
        output=TestOutput.from_backend(backend_output),
    )

    CliOutput.report(report)

    assert "ERROR (flash)" in capsys.readouterr().out
    assert CliOutput._status_color("ERROR (flash)") == "red"


def test_test_report_prints_the_custom_status_of_a_running_backend_command(capsys):
    test = make_test("check.py")

    CliOutput.report(TestReport(test.test_path, "Compiling test"))

    assert "Compiling test" in capsys.readouterr().out
    assert CliOutput._status_color("Compiling test") == "blue"


def test_suite_errored_prints_the_suite_name_in_red_and_the_reason():
    class CaptureConsole:
        renderables = []

        def print(self, renderable, **kwargs):
            self.renderables.append(renderable)

    console = CaptureConsole()
    progress = CliOutput(console=console)
    progress.suite_errored("uno-test", "Not connected: uno.")

    separator = console.renderables[0]
    assert str(separator) == "─" * len("> suite : uno-test   ERROR")
    suite_line = console.renderables[1]
    assert str(suite_line) == "> suite : uno-test   ERROR"
    assert suite_line.spans[-1].style == "red"
    assert console.renderables[2] == separator
    assert [str(item) for item in console.renderables[3:]] == [
        "  ┌ error",
        "  │ Not connected: uno.",
        "  └",
    ]


def test_suite_skipped_prints_the_suite_name_and_status():
    class CaptureConsole:
        renderables = []

        def print(self, renderable, **kwargs):
            self.renderables.append(renderable)

    console = CaptureConsole()
    progress = CliOutput(console=console)
    progress.suite_skipped("uno-test")

    separator = console.renderables[0]
    assert str(separator) == "─" * len("> suite : uno-test   SKIP")
    assert separator.style == "blue"
    suite_line = console.renderables[1]
    assert str(suite_line) == "> suite : uno-test   SKIP"
    assert suite_line.spans[-1].style == "yellow"
    assert console.renderables[2] == separator


def test_test_report_prints_unverified(capsys):
    CliOutput.report(make_report("check.py", TestResult.UNVERIFIED))

    output = capsys.readouterr().out
    assert "check.py" in output
    assert "UNVERIFIED" in output


def test_unverified_report_is_yellow():
    report = make_report("check.py", TestResult.UNVERIFIED)

    text = CliOutput._report_text(report, CliOutput._column_widths([report]))

    assert text.spans[-1].style == "yellow"


def test_report_all_prints_each_report(capsys):
    CliOutput.report_all(
        [
            make_report("first.py", TestResult.PASS),
            make_report("second.py", TestResult.FAIL),
        ]
    )

    output = capsys.readouterr().out
    assert "first.py" in output
    assert "second.py" in output


def test_report_changed_renders_the_report(capsys):
    CliOutput().report_changed(make_report("check.py", TestResult.PASS))

    assert "PASS" in capsys.readouterr().out


def test_test_name_drops_the_tests_directory_prefix():
    test_path = TestPath(
        Path("/project/tests/wifi/ap.ino"),
        Path("tests/wifi/ap.ino"),
        None,
        "ap.ino",
    )

    assert CliOutput._test_name(test_path) == "wifi/ap.ino"


def test_report_all_sizes_columns_to_longest_report():
    output = StringIO()
    CliOutput.report_all(
        [
            make_report("short.py", TestResult.PASS, device="one"),
            make_report(
                "hello-universe.ino",
                TestResult.FAIL,
                device="infineon:psoc6:cy8ckit_062s2_ai",
            ),
        ],
        console=Console(file=output, width=200),
    )

    assert "short.py" in output.getvalue()
    assert "hello-universe.ino" in output.getvalue()
    widths = CliOutput._column_widths(
        [
            make_report("short.py", TestResult.PASS, device="one"),
            make_report(
                "hello-universe.ino",
                TestResult.FAIL,
                device="infineon:psoc6:cy8ckit_062s2_ai",
            ),
        ]
    )
    assert len(widths) == 2
    text = CliOutput._report_text(
        make_report("short.py", TestResult.PASS, device="one"), widths
    ).plain
    assert text.endswith("PASS")
    assert text == "short.py" + " " * (widths[0] - len("short.py") + 2) + "PASS"


def test_progress_sizes_columns_to_longest_report(monkeypatch):
    class FakeLive:
        def __init__(self, renderable, **kwargs):
            self.renderable = renderable

        def start(self):
            pass

        def update(self, renderable):
            self.renderable = renderable

        def stop(self):
            pass

    monkeypatch.setattr("ottu.cli.output.Live", FakeLive)

    progress = CliOutput()
    progress.update(
        make_test(
            "short.py", Device.from_input(DeviceInput(identifier="one"))
        ).test_path,
        "building",
    )
    progress.update(
        make_test("hello-universe.ino").test_path,
        "done",
        device=Device.from_input(
            DeviceInput(identifier="infineon:psoc6:cy8ckit_062s2_ai")
        ),
        result="FAIL",
    )

    table = progress._live.renderable
    assert table.columns[0].width == len("hello-universe.ino")
    assert table.columns[1].width == len("building") + 2


def test_progress_prints_final_status_without_live_spinner(capsys):
    progress = CliOutput()

    progress.update(make_test("check.py").test_path, "done", result="PASS")
    progress.finish()

    assert "check.py" in capsys.readouterr().out


def test_progress_keeps_spinner_across_execution_stages(monkeypatch):
    """Building and flashing update one spinner before it is finalized."""
    events = []

    class FakeSpinner:
        def __init__(self, name, *, style):
            self.name = name
            self.style = style

        def __rich_console__(self, console, options):
            yield Text("spinner")

    class FakeLive:
        def __init__(self, spinner, **kwargs):
            self.spinner = spinner
            events.append(("create", spinner))

        def start(self):
            events.append(("start", self.spinner))

        def update(self, renderable):
            events.append(("update", renderable))

        def stop(self):
            events.append(("stop", self.spinner))

    monkeypatch.setattr("ottu.cli.output.Spinner", FakeSpinner)
    monkeypatch.setattr("ottu.cli.output.Live", FakeLive)

    progress = CliOutput()
    progress.update(make_test("hello-world").test_path, "building")
    spinner = progress._spinners[("hello-world", "")]
    progress.update(make_test("hello-world").test_path, "flashing")
    progress.update(make_test("hello-world").test_path, "done", result="PASS")
    progress.finish()

    assert spinner is not None
    assert spinner.name == "dots6"
    assert progress._reports[0].status == "done"
    assert progress._reports[0].result is TestResult.PASS
    assert len(events[2][1].rows) == 1
    assert [event[0] for event in events] == [
        "create",
        "start",
        "update",
        "update",
        "update",
        "stop",
    ]


def test_progress_stop_clears_active_spinner(monkeypatch):
    class FakeSpinner:
        def __init__(self, name, *, style):
            self.name = name
            self.style = style

        def __rich_console__(self, console, options):
            yield Text("spinner")

    class FakeLive:
        def __init__(self, spinner, **kwargs):
            self.spinner = spinner
            self.stopped = False

        def start(self):
            pass

        def update(self, renderable):
            pass

        def stop(self):
            self.stopped = True

    monkeypatch.setattr("ottu.cli.output.Spinner", FakeSpinner)
    monkeypatch.setattr("ottu.cli.output.Live", FakeLive)

    progress = CliOutput()
    progress.update(make_test("check.py").test_path, "building")
    live = progress._live

    progress.update(make_test("check.py").test_path, "done", result="PASS")
    progress.finish()

    assert live is not None
    assert live.stopped
    assert progress._live is None
    assert progress._spinners == {}


def test_progress_does_not_leave_blank_line_before_separator():
    output = StringIO()
    console = Console(
        file=output,
        width=80,
        force_terminal=True,
        color_system="standard",
    )
    progress = CliOutput(console=console)
    test_path = make_test("check.py").test_path

    progress.suite_started(SuiteReport("smoke", (), (test_path,)))
    progress.update(test_path, "building")
    progress.update(test_path, "done", result="PASS")
    progress.finish()

    rendered = output.getvalue()
    assert "\x1b[0m  \n\x1b[?25h- - -" in rendered
    assert "\n\n" not in rendered


def test_progress_keeps_multiple_reports_in_one_live_render(monkeypatch):
    renders = []

    class FakeLive:
        def __init__(self, renderable, **kwargs):
            renders.append(renderable)

        def start(self):
            pass

        def update(self, renderable):
            renders.append(renderable)

        def stop(self):
            pass

    monkeypatch.setattr("ottu.cli.output.Live", FakeLive)

    progress = CliOutput()
    progress.update(make_test("first.py").test_path, "building")
    progress.update(make_test("second.py").test_path, "flashing")

    assert [CliOutput._test_name(report.test_path) for report in progress._reports] == [
        "first.py",
        "second.py",
    ]
    assert len(renders[-1].rows) == 2


def test_progress_separates_same_test_by_device(monkeypatch):
    class FakeLive:
        def __init__(self, renderable, **kwargs):
            self.renderable = renderable

        def start(self):
            pass

        def update(self, renderable):
            self.renderable = renderable

        def stop(self):
            pass

    monkeypatch.setattr("ottu.cli.output.Live", FakeLive)

    progress = CliOutput()
    progress.update(
        make_test("check.py").test_path,
        "building",
        device=Device.from_input(DeviceInput(identifier="/dev/ttyUSB0")),
    )
    progress.update(
        make_test("check.py").test_path,
        "building",
        device=Device.from_input(DeviceInput(identifier="/dev/ttyUSB1")),
    )

    assert [
        (CliOutput._test_name(report.test_path), CliOutput._device_name(report.device))
        for report in progress._reports
    ] == [
        ("check.py", "/dev/ttyUSB0"),
        ("check.py", "/dev/ttyUSB1"),
    ]


def test_report_devices_indexes_test_and_omits_device_from_result():
    output = StringIO()
    console = Console(file=output, width=160)
    cli_output = CliOutput(console=console)
    device = Device.from_input(
        DeviceInput(name="board", uid="0123456789abcdef", address="/dev/ttyUSB0")
    )
    second_device = Device.from_input(
        DeviceInput(name="board-2", uid="abcdef", address="/dev/ttyUSB1")
    )

    test_path = make_test("check.py", device).test_path
    cli_output.suite_started(
        SuiteReport("smoke", (device, second_device), (test_path,))
    )
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            device=device,
            output=TestOutput.from_device(DeviceOutput((), DeviceOutputResult.PASS)),
        )
    )
    cli_output.finish()

    lines = output.getvalue().splitlines()
    report = output.getvalue()
    assert report.index("> suite : smoke") < report.index("> device [1]")
    assert report.index("> device [1]") < report.index("  name    : board")
    assert report.index("  address : /dev/ttyUSB0") < report.index("[1] check.py")
    assert report.index("[1] check.py") < report.index("all 1 test passed")
    assert "> device [2]\n  name    : board-2\n  uid     : abcdef\n" in report
    assert "  address : /dev/ttyUSB1" in report
    device_details = [
        line for line in lines if line.startswith(("  name", "  uid", "  address"))
    ]
    values = (
        "board",
        "0123456789abcdef",
        "/dev/ttyUSB0",
        "board-2",
        "abcdef",
        "/dev/ttyUSB1",
    )
    assert [line.index(":") for line in device_details] == [10] * 6
    assert [line.index(value) for line, value in zip(device_details, values)] == [
        12
    ] * 6
    separators = [
        line
        for line in lines
        if line and set(line).issubset({"─", "-", " "}) and set(line) != {" "}
    ]
    content_lines = [line for line in lines if line and line not in separators]
    assert separators
    assert len({len(line) for line in separators}) == 1
    separator_line_indices = [
        index for index, line in enumerate(lines) if line in separators
    ]
    assert "-" in separators[2]
    assert set(separators[2]).issubset({"-", " "})
    assert set(separators[3]).issubset({"-", " "})
    assert set(separators[-1]) == {"─"}
    assert (
        separator_line_indices[3]
        < lines.index("> summary : all 1 test passed")
        < separator_line_indices[4]
    )
    assert all(len(line) <= max(map(len, content_lines)) for line in separators)
    assert max(map(len, separators)) == max(map(len, content_lines))
    test_result_line = next(line for line in lines if "[1] check.py" in line)
    assert "PASS" in test_result_line
    assert "[1] check.py [1]" not in test_result_line
    assert "/dev/ttyUSB0" not in test_result_line
    assert "> summary : all 1 test passed" in report


def test_suite_started_has_no_heading_for_an_unnamed_suite():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    device = Device.from_input(DeviceInput(name="board", address="/dev/ttyUSB0"))
    test_path = make_test("check.py", device).test_path

    cli_output.suite_started(SuiteReport(None, (device,), (test_path,)))

    lines = output.getvalue().splitlines()
    assert "suite" not in output.getvalue()
    assert set(lines[0]) == {"─"}
    assert lines[1] == "> device [1]"
    assert len({len(line) for line in lines if set(line) <= {"─", "-", " "}}) == 1


def test_device_output_colors_prefix_and_keys():
    output = StringIO()
    console = Console(file=output, force_terminal=True, color_system="standard")
    device = Device.from_input(
        DeviceInput(name="board", uid="0123456789abcdef", address="/dev/ttyUSB0")
    )

    for line in CliOutput._device_lines(1, device):
        console.print(line)

    rendered = output.getvalue()
    assert "\x1b[36m> device [1]\x1b[0m" in rendered
    assert "\x1b[35mname\x1b[0m   \x1b[35m : \x1b[0mboard" in rendered
    assert "\x1b[35muid\x1b[0m    \x1b[35m : \x1b[0m0123456789abcdef" in rendered
    assert "\x1b[35maddress\x1b[0m\x1b[35m : \x1b[0m/dev/ttyUSB0" in rendered


def test_spaced_separators_are_uncolored_but_continuous_separators_are_blue():
    output = StringIO()
    console = Console(file=output, force_terminal=True, color_system="standard")
    cli_output = CliOutput(console=console)
    cli_output._separator_width = 5

    cli_output._print_separator(spaced=True)
    cli_output._print_separator()

    assert output.getvalue() == "- - -\n\x1b[34m─────\x1b[0m\n"


def test_finish_prints_the_output_of_failed_tests_only():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    passed = make_test("good.py").test_path
    device_failed = make_test("bad.py").test_path
    backend_failed = make_test("broken.py").test_path
    cli_output.suite_started(
        SuiteReport("smoke", (), (passed, device_failed, backend_failed))
    )
    cli_output.report_changed(
        TestReport(
            passed,
            "done",
            output=TestOutput.from_device(
                DeviceOutput(("all fine",), DeviceOutputResult.PASS)
            ),
        )
    )
    cli_output.report_changed(
        TestReport(
            device_failed,
            "done",
            output=TestOutput.from_device(
                DeviceOutput(("expected 1, got 2\n",), DeviceOutputResult.FAIL)
            ),
        )
    )
    cli_output.report_changed(
        TestReport(
            backend_failed,
            "done",
            output=TestOutput.from_backend(
                BackendCmdOutput(
                    "compile", ("[error] bad syntax",), BackendCmdResult.FAILURE, 1
                )
            ),
        )
    )
    cli_output.finish()

    report = output.getvalue()
    assert "  ┌ device output\n  │ expected 1, got 2\n  └\n" in report
    assert "  ┌ compile output\n  │ [error] bad syntax\n  └\n" in report
    assert "backend command exited" not in report
    assert "failed in the device output" not in report
    assert "all fine" not in report
    assert report.index("> summary : only 1 out of 3 tests passed") < report.index(
        "expected 1, got 2"
    )
    lines = report.splitlines()
    summary_index = next(
        index for index, line in enumerate(lines) if "only 1 out of 3 tests" in line
    )
    failure_heading_index = lines.index("> failure details:")
    assert set(lines[summary_index - 1]).issubset({"-", " "})
    assert set(lines[summary_index + 1]) == {"─"}
    assert summary_index + 2 == failure_heading_index
    assert "-" in lines[failure_heading_index + 1]
    assert "-" not in lines[failure_heading_index + 2]
    first_failure_index = failure_heading_index + 2
    assert lines[first_failure_index + 1] == "  ┌ device output"
    device_error_index = lines.index("  │ expected 1, got 2")
    backend_error_index = lines.index("  │ [error] bad syntax")
    assert lines[device_error_index + 1] == "  └"
    assert "-" in lines[device_error_index + 2]
    assert set(lines[-1]) == {"─"}
    assert lines[backend_error_index + 1] == "  └"
    assert backend_error_index + 2 == len(lines) - 1


def test_finish_prints_one_closing_separator_when_nothing_failed():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    test_path = make_test("good.py").test_path
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_device(DeviceOutput((), DeviceOutputResult.PASS)),
        )
    )

    cli_output.finish()

    lines = output.getvalue().splitlines()
    assert "failure details" not in output.getvalue()
    assert lines[-1] == "─" * len(lines[-1])
    assert lines[-2] == "> summary : all 1 test passed"


def test_finish_shows_backend_diagnostics_with_context_only():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    test_path = make_test("build.ino").test_path
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_backend(
                BackendCmdOutput(
                    "build",
                    (
                        "Starting verbose build",
                        "Compiling unrelated file",
                        "In function 'setup':",
                        "src/main.ino:2:3: error: 'err' was not declared",
                        "  err",
                        "  ^~~",
                        "Linking successful objects",
                        "Writing build summary",
                        "Error during build: exit status 1",
                    ),
                    BackendCmdResult.FAILURE,
                    1,
                )
            ),
        )
    )

    cli_output.finish()

    report = output.getvalue()
    assert "src/main.ino:2:3: error: 'err' was not declared" in report
    assert "In function 'setup':" in report
    assert "  err" in report
    assert "  ^~~" in report
    assert "Starting verbose build" not in report
    assert "Compiling unrelated file" not in report
    assert "Linking successful objects" not in report
    assert "Writing build summary" in report
    assert "... output omitted ..." in report


def test_failure_output_is_quoted_in_a_gutter_with_highlighted_errors():
    output = StringIO()
    console = Console(
        file=output, width=160, force_terminal=True, color_system="standard"
    )
    cli_output = CliOutput(console=console)
    test_path = make_test("build.ino").test_path
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_backend(
                BackendCmdOutput(
                    "build",
                    ("a.ino:2:3: error: 'x' was not declared", "", "tail"),
                    BackendCmdResult.FAILURE,
                    1,
                )
            ),
        )
    )

    cli_output.finish()

    rendered = output.getvalue()
    assert "\x1b[1;31merror:\x1b[0m" in rendered
    assert "build output" in rendered
    assert "\x1b[2;34m  │\x1b[0m\n" in rendered


def test_finish_preserves_backend_output_without_recognized_diagnostics():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    test_path = make_test("build.ino").test_path
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_backend(
                BackendCmdOutput(
                    "build",
                    ("custom tool returned status 2", "use --help for details"),
                    BackendCmdResult.FAILURE,
                    2,
                )
            ),
        )
    )

    cli_output.finish()

    report = output.getvalue()
    assert "custom tool returned status 2" in report
    assert "use --help for details" in report


def test_finish_reports_a_timed_out_backend_command():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    test_path = make_test("check.py").test_path
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_backend(
                BackendCmdOutput("program", (), BackendCmdResult.TIMEOUT, -9)
            ),
        )
    )
    cli_output.finish()

    assert "  ┌ program output (timed out)\n  └\n" in output.getvalue()


def test_finish_reports_an_errored_test_with_its_message():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    test_path = make_test("check.py").test_path
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_error("Could not open the device: port busy"),
        )
    )
    cli_output.finish()

    report = output.getvalue()
    assert "> summary : all 1 test errored" in report
    assert "check.py  ERROR" in report
    assert "  ┌ error\n  │ Could not open the device: port busy\n  └\n" in report


def test_finish_summary_does_not_list_the_tests_by_group():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    reports = [
        make_report("a.py", TestResult.PASS),
        make_report("b.py", TestResult.UNVERIFIED),
        make_report("c.py", TestResult.FAIL),
    ]
    cli_output.suite_started(
        SuiteReport("smoke", (), tuple(report.test_path for report in reports))
    )
    for report in reports:
        cli_output.report_changed(report)
    cli_output.finish()

    report = output.getvalue()
    assert "> summary : only 1 out of 3 tests passed" in report
    assert " - passed" not in report
    assert " - failed" not in report


def run_suite(cli_output, name, results):
    reports = [
        make_report(f"{name}{index}.py", result) for index, result in enumerate(results)
    ]
    cli_output.suite_started(
        SuiteReport(name, (), tuple(report.test_path for report in reports))
    )
    for report in reports:
        cli_output.report_changed(report)
    cli_output.finish()


def test_plan_finished_lists_the_suites_by_outcome():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    run_suite(cli_output, "good", [TestResult.PASS, TestResult.PASS])
    run_suite(cli_output, "loose", [TestResult.PASS, TestResult.UNVERIFIED])
    run_suite(cli_output, "bad", [TestResult.PASS, TestResult.FAIL])
    run_suite(cli_output, "broken", [TestResult.ERROR])
    cli_output.suite_skipped("nodevice")
    output.truncate(0)
    output.seek(0)

    cli_output.plan_finished()

    lines = output.getvalue().splitlines()
    assert lines[1:] == [
        "> plan summary : only 1 out of 5 suites passed",
        " - passed     : good",
        " - skipped    : nodevice",
        " - unverified : loose",
        " - failed     : bad",
        " - errored    : broken",
        lines[0],
    ]
    assert set(lines[0]) == {"═"}
    assert len(lines[0]) == max(map(len, lines[1:-1]))


def test_plan_finished_does_not_list_the_suites_when_all_passed():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    run_suite(cli_output, "first", [TestResult.PASS])
    run_suite(cli_output, "second", [TestResult.PASS])
    output.truncate(0)
    output.seek(0)

    cli_output.plan_finished()

    assert "> plan summary : all 2 suites passed" in output.getvalue()
    assert " - passed" not in output.getvalue()


def test_plan_finished_counts_a_suite_without_tests_as_unverified():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    run_suite(cli_output, "empty", [])
    assert "> summary : no tests" in output.getvalue()
    output.truncate(0)
    output.seek(0)

    cli_output.plan_finished()

    assert " - unverified : empty" in output.getvalue()
    assert "> plan summary : none of the 1 suite passed" in output.getvalue()


def test_plan_finished_prints_nothing_without_suites():
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))

    cli_output.plan_finished()

    assert output.getvalue() == ""


def test_finish_colors_the_summary():
    output = StringIO()
    console = Console(file=output, force_terminal=True, color_system="standard")
    cli_output = CliOutput(console=console)
    report = make_report("a.py", TestResult.PASS)
    cli_output.suite_started(SuiteReport("smoke", (), (report.test_path,)))
    cli_output.report_changed(report)
    cli_output.finish()

    assert (
        "\x1b[34m> summary :\x1b[0m all \x1b[32m1\x1b[0m test \x1b[32mpassed\x1b[0m"
        in output.getvalue()
    )


def test_finish_prints_a_diff_for_failed_tests_with_an_expected_output(tmp_path):
    test_file = tmp_path / "check.py"
    (tmp_path / "check.py.exp").write_text(
        "=== ottu begin ===\nready\nPASS\n=== ottu end ===\n"
    )
    test_path = TestPath(test_file, test_file, None, test_file.name)
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_device(
                DeviceOutput(("ready\n", "FAIL\n"), DeviceOutputResult.FAIL)
            ),
        )
    )

    cli_output.finish()

    report = output.getvalue()
    assert "  ┌ output diff (expected → actual)" in report
    assert "  │ -PASS\n  │ +FAIL\n  └\n" in report
    assert "  ┌ device output" not in report


def test_finish_falls_back_to_the_device_output_when_the_expected_file_is_unreadable(
    tmp_path, monkeypatch
):
    test_file = tmp_path / "check.py"
    (tmp_path / "check.py.exp").write_text("PASS\n")

    def unreadable(*_args, **_kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(DeviceOutputParserExpected, "expected_lines", unreadable)
    test_path = TestPath(test_file, test_file, None, test_file.name)
    output = StringIO()
    cli_output = CliOutput(console=Console(file=output, width=160))
    cli_output.suite_started(SuiteReport("smoke", (), (test_path,)))
    cli_output.report_changed(
        TestReport(
            test_path,
            "done",
            output=TestOutput.from_device(
                DeviceOutput(("FAIL\n",), DeviceOutputResult.FAIL)
            ),
        )
    )

    cli_output.finish()

    report = output.getvalue()
    assert "  ┌ device output\n  │ FAIL\n  └\n" in report
    assert "output diff" not in report
