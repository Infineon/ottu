"""Generic device output parser tests."""

import pytest
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputOpts,
    DeviceOutputParser,
    DeviceOutputParserUnity,
    DeviceOutputResult,
)

from .helpers import FakeSerial, make_opts


class LowercaseOutputParser(DeviceOutputParser):
    def line_parser(self, line: bytes) -> str:
        return line.decode().strip().lower()

    def all_lines_parser(self, lines: list[str]) -> DeviceOutput:
        result = (
            DeviceOutputResult.PASS
            if lines[-1] == "pass"
            else DeviceOutputResult.UNVERIFIED
        )
        return DeviceOutput(tuple(lines), result)


class TerminalResultOutputParser(DeviceOutputParser):
    def all_lines_parser(self, lines: list[str]) -> DeviceOutput:
        result = DeviceOutputResult.UNVERIFIED
        for line in lines:
            normalized_line = line.strip().upper()
            if normalized_line == DeviceOutputResult.PASS.value:
                result = DeviceOutputResult.PASS
            elif normalized_line == DeviceOutputResult.FAIL.value:
                result = DeviceOutputResult.FAIL
        return DeviceOutput(tuple(lines), result)


def test_parser_reads_parses_and_prints_serial_output():
    connection = FakeSerial([b"ready\r\n", b"PASS\n"])

    output = LowercaseOutputParser(make_opts()).parse(connection)

    assert output.lines == ("ready", "pass")
    assert output.result is DeviceOutputResult.PASS


def test_parser_joins_a_line_split_by_a_read_timeout():
    connection = FakeSerial([b"TEST(a, slow)", b" PASS\r\n", b"OK\n"])

    output = DeviceOutputParserUnity(make_opts()).parse(connection)

    assert output.lines == ("TEST(a, slow) PASS", "OK")


def test_parser_keeps_a_trailing_line_without_newline():
    connection = FakeSerial([b"first\n", b"partial"])

    output = DeviceOutputParserUnity(make_opts()).parse(connection)

    assert output.lines == ("first", "partial")


def test_parser_returns_device_reported_failure():
    connection = FakeSerial([b"FAIL\n"])

    output = TerminalResultOutputParser(make_opts()).parse(connection)

    assert output.lines == ("FAIL",)
    assert output.result is DeviceOutputResult.FAIL


def test_parser_stops_reading_at_end_marker():
    connection = FakeSerial(
        [b"=== ottu begin ===\n", b"ready\n", b"=== ottu end ===\n", b"after\n"]
    )

    output = DeviceOutputParser(make_opts()).parse(connection)

    assert output.lines == ("ready",)
    assert list(connection.lines) == [b"after\n"]


def test_parser_keeps_every_line_when_framing_is_disabled():
    connection = FakeSerial(
        [b"=== ottu begin ===\n", b"ready\n", b"=== ottu end ===\n", b"after\n"]
    )

    output = DeviceOutputParser(make_opts(framed_output_opts=None)).parse(connection)

    assert output.lines == (
        "=== ottu begin ===",
        "ready",
        "=== ottu end ===",
        "after",
    )


def test_parser_fails_when_begin_marker_has_no_end():
    output = DeviceOutputParserUnity(make_opts()).parse(
        FakeSerial(
            [
                b"=== ottu begin ===\n",
                b"6 Tests 0 Failures 0 Ignored\n",
            ]
        )
    )

    assert output == DeviceOutput(
        ("6 Tests 0 Failures 0 Ignored",), DeviceOutputResult.FAIL
    )


def test_parser_default_decodes_invalid_bytes():
    connection = FakeSerial([b"ready\xff\n"])

    output = DeviceOutputParser(make_opts()).parse(connection)

    assert output.lines == ("ready\ufffd",)
    assert output.result is DeviceOutputResult.UNVERIFIED


def test_parser_waits_through_empty_reads():
    connection = FakeSerial([b"first\n", b"", b"second\n", b""])
    clock_values = iter((0.0, 0.0, 1.0, 1.0, 2.0, 6.0))

    output = DeviceOutputParser(
        DeviceOutputOpts(idle_timeout=5.0),
        clock=lambda: next(clock_values),
    ).parse(connection)

    assert output.lines == ("first", "second")


def test_parser_propagates_reading_failure():
    connection = FakeSerial([])

    def fail_readline():
        raise RuntimeError("serial read failed")

    connection.readline = fail_readline

    with pytest.raises(RuntimeError, match="serial read failed"):
        DeviceOutputParser(make_opts()).parse(connection)
