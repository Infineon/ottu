"""Expected-output device output parser tests."""

import pytest
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputFrameOpts,
    DeviceOutputParserExpected,
    DeviceOutputResult,
)

from .helpers import FakeSerial, make_opts


def expected_parser(tmp_path, expected_text=None, expected_bytes=None, **opts):
    """Create an expected-output parser for a test with a sibling .exp file."""
    expected_output = tmp_path / "check.py.exp"
    if expected_bytes is not None:
        expected_output.write_bytes(expected_bytes)
    else:
        expected_output.write_text(expected_text, encoding="utf-8")
    return DeviceOutputParserExpected(make_opts(**opts), expected_output)


def test_expected_output_parser_passes_matching_output(tmp_path):
    parser = expected_parser(tmp_path, "ready\nPASS\n")

    output = parser.parse(FakeSerial([b"ready\n", b"PASS\n"]))

    assert output == DeviceOutput(("ready\n", "PASS\n"), DeviceOutputResult.PASS)


def test_expected_output_parser_fails_different_output(tmp_path):
    parser = expected_parser(tmp_path, "ready\nPASS\n")

    output = parser.parse(FakeSerial([b"ready\n", b"FAIL\n"]))

    assert output == DeviceOutput(("ready\n", "FAIL\n"), DeviceOutputResult.FAIL)


def test_expected_output_parser_preserves_line_ending_semantics(tmp_path):
    parser = expected_parser(tmp_path, expected_bytes=b"ready\r\n")

    output = parser.parse(FakeSerial([b"ready\n"]))

    assert output.result is DeviceOutputResult.FAIL


def test_expected_output_parser_compares_only_framed_output(tmp_path):
    parser = expected_parser(
        tmp_path,
        "=== ottu begin 42 ===\nready\nPASS\n=== ottu end 42 ===\n",
        framed_output_opts=DeviceOutputFrameOpts(token="42"),
    )

    output = parser.parse(
        FakeSerial(
            [
                b"boot message\n",
                b"=== ottu begin 42 ===\n",
                b"ready\n",
                b"PASS\n",
                b"=== ottu end 42 ===\n",
                b"shutdown message\n",
            ]
        )
    )

    assert output == DeviceOutput(("ready\n", "PASS\n"), DeviceOutputResult.PASS)


def test_expected_output_parser_accepts_end_marker_without_begin(tmp_path):
    parser = expected_parser(tmp_path, "ready\nPASS\n")

    output = parser.parse(FakeSerial([b"ready\n", b"PASS\n", b"=== ottu end ===\n"]))

    assert output == DeviceOutput(("ready\n", "PASS\n"), DeviceOutputResult.PASS)


def test_expected_output_parser_compares_markers_when_framing_is_disabled(tmp_path):
    parser = expected_parser(
        tmp_path,
        "=== ottu begin ===\nready\n=== ottu end ===\n",
        framed_output_opts=None,
    )

    output = parser.parse(
        FakeSerial([b"=== ottu begin ===\n", b"ready\n", b"=== ottu end ===\n"])
    )

    assert output.result is DeviceOutputResult.PASS
    assert output.lines == (
        "=== ottu begin ===\n",
        "ready\n",
        "=== ottu end ===\n",
    )


def test_expected_output_parser_rejects_different_frame_tokens(tmp_path):
    parser = expected_parser(
        tmp_path, "ready\n", framed_output_opts=DeviceOutputFrameOpts(token="41")
    )

    with pytest.raises(ValueError, match="does not match the compiled tests"):
        parser.parse(
            FakeSerial(
                [
                    b"=== ottu begin 41 ===\n",
                    b"ready\n",
                    b"=== ottu end 42 ===\n",
                ]
            )
        )


def test_expected_file_for_is_the_sibling_exp_file(tmp_path):
    (tmp_path / "check.py.exp").write_text("ready\n", encoding="utf-8")

    assert DeviceOutputParserExpected.expected_file_for(tmp_path / "check.py") == (
        tmp_path / "check.py.exp"
    )


def test_expected_file_for_is_none_without_an_exp_file(tmp_path):
    assert DeviceOutputParserExpected.expected_file_for(tmp_path / "check.py") is None


def test_expected_output_diff_shows_changed_lines():
    diff = DeviceOutputParserExpected.diff(("ready\n", "PASS\n"), ("ready\n", "FAIL\n"))

    assert diff == (
        "--- expected",
        "+++ actual",
        "@@ -1,2 +1,2 @@",
        " ready",
        "-PASS",
        "+FAIL",
    )


def test_expected_output_diff_keeps_carriage_returns_visible():
    diff = DeviceOutputParserExpected.diff(("ready\r\n",), ("ready\n",))

    assert diff[-2:] == ("-ready\\r", "+ready")


def test_expected_output_diff_is_empty_for_equal_output():
    assert DeviceOutputParserExpected.diff(("ready\n",), ("ready\n",)) == ()
