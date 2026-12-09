"""Human-readable reporting for the Ottu command line."""

import re
import sys
from collections import Counter
from pathlib import Path

from rich.cells import cell_len
from rich.console import Console
from rich.live import Live
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

from ottu.backend.result import BackendCmdOutput, BackendCmdResult
from ottu.device import Device
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputFrameOpts,
    DeviceOutputParserExpected,
    DeviceOutputResult,
)
from ottu.suite.report import SuiteReport
from ottu.test import TestOutput, TestPath, TestReport, TestResult

_DIAGNOSTIC_MARKER = re.compile(
    r"\b(?:\w*error|fatal|exception|failed|failure|traceback)\b"
    r"|undefined reference|not found",
    re.IGNORECASE,
)
_ERROR_HIGHLIGHT = re.compile(r"\b(?:fatal )?error:", re.IGNORECASE)
_OMITTED_MARKER = "... output omitted ..."
_RESULT_GROUPS = {
    TestResult.PASS: "passed",
    TestResult.FAIL: "failed",
    TestResult.UNVERIFIED: "unverified",
    TestResult.ERROR: "errored",
}
_SUMMARY_COLORS = {
    "passed": "green",
    "skipped": "yellow",
    "unverified": "yellow",
    "incomplete": "bright_black",
    "failed": "red",
    "errored": "red",
}


class CliOutput:
    """Render test reports for a human-readable CLI run."""

    _STATUS_COLORS = {
        "connecting": "gray",
        "building": "blue",
        "programming": "dark_orange",
        "backend": "blue",
        "executing": "purple",
        "retrying": "yellow",
        "done": "green",
        "PASS": "green",
        "FAIL": "red",
        "ERROR": "red",
        "UNVERIFIED": "yellow",
    }

    def __init__(self, *, console: Console | None = None) -> None:
        self._console = console or Console(file=sys.stdout)
        self._live: Live | None = None
        self._reports: list[TestReport] = []
        self._spinners: dict[tuple[str, str | int | None], Spinner] = {}
        self._device_indexes: dict[tuple[str | None, str | None, str | None], int] = {}
        self._suite_active = False
        self._suite_name: str | None = None
        self._suite_outcomes: list[tuple[str, str]] = []
        self._separator_width = 0

    def suite_started(self, report: SuiteReport) -> None:
        """Start a suite report with its devices and fresh test results.

        Only a named suite, such as one of a plan, gets a heading.
        """
        devices = report.devices
        test_paths = report.test_paths
        self._reports.clear()
        self._spinners.clear()
        self._device_indexes = {
            self._device_identity(device): index
            for index, device in enumerate(devices, start=1)
        }
        self._suite_active = True
        self._suite_name = report.name
        suite_line = None
        if report.name:
            suite_line = Text(f"> suite : {report.name}")
            suite_line.stylize("blue", 0, len("> suite :"))
        device_lines = tuple(
            line
            for index, device in enumerate(devices, start=1)
            for line in self._device_lines(index, device)
        )
        test_lines = tuple(
            f"{self._display_name(path, len(devices) or None)}  UNVERIFIED"
            for path in test_paths
        )
        lines = [
            *([suite_line.plain] if suite_line else []),
            *(line.plain for line in device_lines),
            *test_lines,
            self._all_passed_text(len(test_paths)),
        ]
        if not devices:
            lines.append("no devices")
        self._separator_width = max(cell_len(line) for line in lines)

        self._print_separator()
        if suite_line:
            self._console.print(suite_line)
            self._print_separator()
        for line in device_lines:
            self._print_line(line)
        if not devices:
            self._print_line(Text("no devices"))
        self._print_separator(spaced=True)

    def suite_skipped(self, name: str) -> None:
        """Print a plan suite that could not be run with the available devices."""
        self._suite_outcomes.append((name, "skipped"))
        suite_line = Text(f"> suite : {name}   SKIP")
        suite_line.stylize("blue", 0, len("> suite :"))
        suite_line.stylize("yellow", len(suite_line.plain) - len("SKIP"))
        separator = Text("─" * cell_len(suite_line.plain), style="blue")
        self._console.print(separator, soft_wrap=True)
        self._console.print(suite_line)
        self._console.print(separator, soft_wrap=True)

    def suite_errored(self, name: str, message: str) -> None:
        """Print a plan suite that could not start, and why.

        Unlike a skipped suite, it applies to this bench: its devices are
        listed but cannot be used, which is a fault to fix.
        """
        self._suite_outcomes.append((name, "errored"))
        suite_line = Text(f"> suite : {name}   ERROR")
        suite_line.stylize("blue", 0, len("> suite :"))
        suite_line.stylize("red", len(suite_line.plain) - len("ERROR"))
        separator = Text("─" * cell_len(suite_line.plain), style="blue")
        self._console.print(separator, soft_wrap=True)
        self._console.print(suite_line)
        self._console.print(separator, soft_wrap=True)
        self._print_external_output("error", (message,))

    @staticmethod
    def _device_lines(index: int, device: Device) -> tuple[Text, ...]:
        """Format one device as a colored heading and stacked values."""
        label = f"> device [{index}]"
        heading = Text(label, style="cyan")
        values = []
        key_width = max(map(len, ("name", "uid", "address")))
        for key in ("name", "uid", "address"):
            line = Text("  ")
            line.append(key, style="magenta")
            line.append(" " * (key_width - len(key)))
            line.append(" : ", style="magenta")
            line.append(str(device.get(key) or "-"))
            values.append(line)
        return (heading, *values)

    @staticmethod
    def report(report: TestReport, *, console: Console | None = None) -> None:
        """Print one test report."""
        console = console or Console(file=sys.stdout)
        widths = CliOutput._column_widths([report])
        console.print(CliOutput._report_text(report, widths), soft_wrap=True)

    @classmethod
    def report_all(
        cls, reports: list[TestReport], *, console: Console | None = None
    ) -> None:
        """Print all test reports."""
        console = console or Console(file=sys.stdout)
        widths = cls._column_widths(reports)
        for report in reports:
            console.print(cls._report_text(report, widths), soft_wrap=True)

    def update(
        self,
        test_path: TestPath,
        status: str,
        device: Device | None = None,
        result: str | None = None,
    ) -> None:
        report = TestReport(
            test_path,
            status,
            device=device,
            output=TestOutput.from_device(DeviceOutput((), DeviceOutputResult(result)))
            if result is not None
            else None,
        )
        self._update_report(report)

    def _update_report(self, report: TestReport) -> None:
        """Store and render one report event."""
        name = self._test_name(report.test_path)
        device = self._device_name(report.device)
        device_index = self._device_index(report.device)
        status = self._display_status(report)
        report_key = (
            name,
            device_index if device_index is not None else device,
        )
        report_index = next(
            (
                index
                for index, current in enumerate(self._reports)
                if (
                    self._test_name(current.test_path),
                    (
                        self._device_index(current.device)
                        if self._device_index(current.device) is not None
                        else self._device_name(current.device)
                    ),
                )
                == report_key
            ),
            None,
        )
        if report_index is None:
            self._reports.append(report)
        else:
            self._reports[report_index] = report

        if report.finished:
            self._spinners.pop(report_key, None)
        else:
            spinner = self._spinners.get(report_key)
            if spinner is None:
                spinner = Spinner("dots6", style=self._STATUS_COLORS.get(status))
                self._spinners[report_key] = spinner
            else:
                spinner.style = self._STATUS_COLORS.get(status)

        if self._live is None:
            if self._spinners:
                self._live = Live(
                    self._render_reports(),
                    console=self._console,
                    refresh_per_second=5,
                )
                self._live.start()
            else:
                self._console.print(
                    self._report_text(
                        report,
                        self._column_widths([report], self._device_indexes),
                        device_index,
                    ),
                    soft_wrap=True,
                )
            return

        self._live.update(self._render_reports())

    def finish(self) -> None:
        """Finalize test progress and print the suite result summary."""
        if self._live is not None:
            self._live.update(self._render_reports())
            self._live.stop()
            self._live = None
            if not self._console.is_terminal:
                self._console.print()
        self._spinners.clear()
        if not self._suite_active:
            return

        counts = Counter(self._result_group(report) for report in self._reports)
        self._print_separator(spaced=True)
        self._console.print(
            self._summary_heading("summary", "test", counts), soft_wrap=True
        )
        self._print_failures()
        self._print_separator()
        self._suite_active = False
        if self._suite_name is not None:
            self._suite_outcomes.append((self._suite_name, self._suite_group(counts)))

    def plan_finished(self) -> None:
        """Print the final report of a plan: the verdict on its suites.

        The suites are listed by outcome unless every one of them passed.
        """
        if not self._suite_outcomes:
            return

        groups: dict[str, list[str]] = {label: [] for label in _SUMMARY_COLORS}
        for name, group in self._suite_outcomes:
            groups[group].append(name)
        counts = Counter(group for _, group in self._suite_outcomes)
        heading = self._summary_heading("plan summary", "suite", counts)
        lines = [heading]
        if counts["passed"] != len(self._suite_outcomes):
            lines.extend(self._group_lines(groups))
        self._separator_width = max(cell_len(line.plain) for line in lines)
        self._print_separator(char="═")
        for line in lines:
            self._console.print(line, soft_wrap=True)
        self._print_separator(char="═")
        self._suite_outcomes.clear()

    @staticmethod
    def _all_passed_text(total: int) -> str:
        """Return the widest all-passed verdict, which sizes the separators."""
        return f"> summary : all {total} {'test' if total == 1 else 'tests'} passed"

    @staticmethod
    def _result_group(report: TestReport) -> str:
        """Return the summary group of a test: its result, or incomplete."""
        result = report.result
        return "incomplete" if result is None else _RESULT_GROUPS[result]

    @staticmethod
    def _suite_group(counts: Counter[str]) -> str:
        """Return the outcome of a suite from the groups of its tests.

        A suite passes only if all its tests do; one without tests verified
        nothing.
        """
        if not counts:
            return "unverified"
        for group in ("failed", "errored", "incomplete", "unverified"):
            if counts[group]:
                return group
        return "passed"

    @staticmethod
    def _summary_heading(label: str, noun: str, counts: Counter[str]) -> Text:
        """Format the verdict on the tests of a suite or the suites of a plan."""
        total = sum(counts.values())
        passed = counts["passed"]
        heading = Text(f"> {label} : ")
        heading.stylize("blue", 0, len(f"> {label} :"))
        if total == 0:
            heading.append(f"no {noun}s")
            return heading

        noun = noun if total == 1 else f"{noun}s"
        if passed == total:
            heading.append("all ")
            heading.append(str(passed), style="green")
            heading.append(f" {noun} ")
            heading.append("passed", style="green")
        elif passed > 0:
            heading.append("only ")
            heading.append(str(passed), style="green")
            heading.append(" out of ")
            heading.append(str(total), style="blue")
            heading.append(f" {noun} passed")
        elif counts["failed"] == total or counts["errored"] == total:
            verdict = "failed" if counts["failed"] == total else "errored"
            heading.append("all ")
            heading.append(str(total), style="red")
            heading.append(f" {noun} ")
            heading.append(verdict, style="red")
        else:
            heading.append("none of the ")
            heading.append(str(total), style="blue")
            heading.append(f" {noun} passed")
        return heading

    @staticmethod
    def _group_lines(groups: dict[str, list[str]]) -> list[Text]:
        """Format one line of names for each non-empty group."""
        width = max(map(len, groups))
        return [
            Text(
                f" - {label:<{width}} : {', '.join(names)}",
                style=_SUMMARY_COLORS[label],
            )
            for label, names in groups.items()
            if names
        ]

    def _print_failures(self) -> None:
        """Print the captured output of every failed or errored test of the suite."""
        failures = [
            (report, report.output)
            for report in self._reports
            if report.output is not None
            and report.result in (TestResult.FAIL, TestResult.ERROR)
        ]
        if not failures:
            return

        self._print_separator()
        failure_heading = Text("> failure details:", style="blue")
        self._console.print(failure_heading, soft_wrap=True)
        for report, output in failures:
            heading = Text(
                self._display_name(report.test_path, self._device_index(report.device))
            )
            heading.append("  ")
            heading.append(self._display_status(report), style="red")
            self._print_separator(spaced=True)
            self._console.print(heading, soft_wrap=True)
            if (diff := self._expected_diff(report, output)) is not None:
                self._print_external_output(
                    "output diff (expected → actual)", diff, is_diff=True
                )
            else:
                self._print_external_output(
                    self._output_label(output), self._diagnostic_lines(output)
                )

    @staticmethod
    def _expected_diff(
        report: TestReport, output: TestOutput
    ) -> tuple[str, ...] | None:
        """Diff a failed test's device output against its expected-output file."""
        if report.result is not TestResult.FAIL or not isinstance(
            output.source, DeviceOutput
        ):
            return None
        expected_file = DeviceOutputParserExpected.expected_file_for(
            report.test_path.absolute_path
        )
        if expected_file is None:
            return None
        try:
            expected = DeviceOutputParserExpected.expected_lines(
                expected_file, DeviceOutputFrameOpts(token=None)
            )
        except OSError:
            return None
        return DeviceOutputParserExpected.diff(expected, output.lines) or None

    def _print_external_output(
        self, label: str, lines: tuple[str, ...], *, is_diff: bool = False
    ) -> None:
        """Print text produced by another tool in a gutter that marks it as quoted."""
        gutter_style = "blue dim"
        header = Text("  ┌ ", style=gutter_style)
        header.append(label, style="blue")
        self._console.print(header, soft_wrap=True)
        for line in lines:
            body = Text(f" {line.rstrip()}" if line.strip() else "")
            if is_diff:
                body.stylize(self._diff_style(line))
            elif line == _OMITTED_MARKER:
                body.stylize("dim italic")
            else:
                body.highlight_regex(_ERROR_HIGHLIGHT, "bold red")
            text = Text()
            text.append("  │", style=gutter_style)
            text.append_text(body)
            self._console.print(text, soft_wrap=True)
        self._console.print(Text("  └", style=gutter_style), soft_wrap=True)

    @staticmethod
    def _diff_style(line: str) -> str:
        """Color a unified diff line by what it adds, removes or locates."""
        if line.startswith(("---", "+++")):
            return "bold"
        if line.startswith("@@"):
            return "cyan"
        if line.startswith("-"):
            return "red"
        if line.startswith("+"):
            return "green"
        return ""

    @staticmethod
    def _diagnostic_lines(output: TestOutput) -> tuple[str, ...]:
        """Select backend error lines and nearby context from captured output."""
        if not isinstance(output.source, BackendCmdOutput) or not output.lines:
            return output.lines

        matches = [
            index
            for index, line in enumerate(output.lines)
            if _DIAGNOSTIC_MARKER.search(line)
        ]
        if not matches:
            return output.lines

        selected = {
            index
            for match in matches
            for index in range(
                max(0, match - 1),
                min(len(output.lines), match + 3),
            )
        }
        lines: list[str] = []
        previous = -2
        for index, line in enumerate(output.lines):
            if index not in selected:
                continue
            if previous >= 0 and index > previous + 1:
                lines.append(_OMITTED_MARKER)
            lines.append(line)
            previous = index
        return tuple(lines)

    @staticmethod
    def _output_label(output: TestOutput) -> str:
        """Name the tool output, noting when its backend command timed out."""
        source = output.source
        if isinstance(source, DeviceOutput):
            return "device output"
        if not isinstance(source, BackendCmdOutput):
            return "error"
        if source.result is BackendCmdResult.TIMEOUT:
            return f"{source.name} output (timed out)"
        return f"{source.name} output"

    def _print_line(self, line: Text) -> None:
        self._console.print(line, soft_wrap=True)

    def _print_separator(self, *, spaced: bool = False, char: str = "─") -> None:
        if spaced:
            line = ("- " * ((self._separator_width + 1) // 2))[: self._separator_width]
        else:
            line = char * self._separator_width
        separator = Text(line)
        if not spaced:
            separator.stylize("blue")
        self._console.print(separator, soft_wrap=True)

    def report_changed(self, report: TestReport) -> None:
        """Render a typed execution report event."""
        self._update_report(report)

    def _render_reports(self) -> Table:
        name_width, status_width = self._column_widths(
            self._reports, self._device_indexes
        )
        table = Table.grid(padding=(0, 2))
        table.add_column(width=name_width, no_wrap=True)
        table.add_column(width=status_width + 2, no_wrap=True)
        for report in self._reports:
            report_key = (
                self._test_name(report.test_path),
                (
                    self._device_index(report.device)
                    if self._device_index(report.device) is not None
                    else self._device_name(report.device)
                ),
            )
            spinner = self._spinners.get(report_key)
            status = self._status_text(self._display_status(report))
            if spinner:
                spinner_table = Table.grid(padding=(0, 1))
                spinner_table.add_column(no_wrap=True)
                spinner_table.add_column(no_wrap=True)
                spinner_table.add_row(status, spinner)
                status_column: Table | Text = spinner_table
            else:
                status_column = status
            table.add_row(
                Text(
                    self._display_name(
                        report.test_path,
                        self._device_index(report.device),
                    )
                ),
                status_column,
            )
        return table

    @classmethod
    def _column_widths(
        cls,
        reports: list[TestReport],
        device_indexes: dict[tuple[str | None, str | None, str | None], int]
        | None = None,
    ) -> tuple[int, int]:
        """Return widths sized to the longest value in each report column."""
        return (
            max(
                (
                    len(
                        cls._display_name(
                            report.test_path,
                            cls._device_index_from_map(report.device, device_indexes),
                        )
                    )
                    for report in reports
                ),
                default=0,
            ),
            max((len(cls._display_status(report)) for report in reports), default=0),
        )

    @classmethod
    def _report_text(
        cls,
        report: TestReport,
        widths: tuple[int, int],
        device_index: int | None = None,
    ) -> Text:
        """Format one report using the supplied dynamic column widths."""
        name_width, _ = widths
        column_gap = "  "
        display_name = cls._display_name(report.test_path, device_index)
        text = Text(f"{display_name:<{name_width}}{column_gap}")
        status = cls._display_status(report)
        text.append(status, style=cls._status_color(status))
        return text

    @staticmethod
    def _display_status(report: TestReport) -> str:
        """Return the result of a finished test, else its status."""
        result = report.result
        if result is None:
            return report.status
        if report.failed_command is not None:
            return f"{result.value} ({report.failed_command})"
        return result.value

    @staticmethod
    def _test_name(test_path: TestPath) -> str:
        """Return the test path relative to the configured working directory."""
        relative_path = Path(test_path.working_dir_relative_path)
        if not relative_path.is_absolute() and relative_path.parts[0:1] in {
            ("test",),
            ("tests",),
        }:
            relative_path = Path(*relative_path.parts[1:])
        return (
            test_path.file_name
            if relative_path.is_absolute()
            else relative_path.as_posix()
        )

    @classmethod
    def _display_name(cls, test_path: TestPath, device_index: int | None = None) -> str:
        """Prefix a test path with its assigned device index."""
        name = cls._test_name(test_path)
        if device_index is not None:
            name = f"[{device_index}] {name}"
        return name

    @staticmethod
    def _device_name(device: Device | None) -> str:
        """Return the resolved device name for display."""
        if device is None:
            return ""
        return device.name or device.get("address") or ""

    @staticmethod
    def _device_identity(
        device: Device,
    ) -> tuple[str | None, str | None, str | None]:
        """Return the identifying values used to map a device to its index."""
        return device.name, device.get("uid"), device.get("address")

    def _device_index(self, device: Device | None) -> int | None:
        if device is None:
            return None
        return self._device_indexes.get(self._device_identity(device))

    @classmethod
    def _device_index_from_map(
        cls,
        device: Device | None,
        device_indexes: dict[tuple[str | None, str | None, str | None], int] | None,
    ) -> int | None:
        if device is None or device_indexes is None:
            return None
        return device_indexes.get(cls._device_identity(device))

    @classmethod
    def _status_color(cls, status: str) -> str:
        """Return the color of a status, ignoring a ``(command)`` suffix."""
        return cls._STATUS_COLORS.get(status.partition(" (")[0], "blue")

    @classmethod
    def _status_text(cls, status: str) -> Text:
        text = Text()
        text.append(status, style=cls._status_color(status))
        return text
