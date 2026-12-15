"""Unity device output parser tests."""

import pytest
from ottu.device_output import (
    DeviceOutput,
    DeviceOutputFrameOpts,
    DeviceOutputParserType,
    DeviceOutputParserUnity,
    DeviceOutputResult,
)

from .helpers import FakeSerial, make_opts


def test_unity_output_parser_extracts_framed_output_and_summary():
    output = DeviceOutputParserUnity(
        make_opts(framed_output_opts=DeviceOutputFrameOpts(token="10"))
    ).parse(
        FakeSerial(
            [
                b"boot message\n",
                b"=== ottu begin 10 ===\n",
                b"Unity test run 1 of 1\n",
                b"TEST(interrupts, rising_edge) PASS\n",
                b"6 Tests 0 Failures 0 Ignored\n",
                b"OK\n",
                b"=== ottu end 10 ===\n",
                b"shutdown message\n",
            ]
        )
    )

    assert output.lines == (
        "Unity test run 1 of 1",
        "TEST(interrupts, rising_edge) PASS",
        "6 Tests 0 Failures 0 Ignored",
        "OK",
    )
    assert output.result is DeviceOutputResult.PASS


def test_unity_output_parser_fails_on_unity_failures():
    output = DeviceOutputParserUnity(make_opts()).parse(
        FakeSerial([b"6 Tests 1 Failures 0 Ignored\n"])
    )

    assert output.result is DeviceOutputResult.FAIL


def test_unity_output_parser_is_unverified_without_summary_when_auto_detected():
    output = DeviceOutputParserUnity(make_opts()).parse(
        FakeSerial([b"hello\n", b"world\n"])
    )

    assert output == DeviceOutput(("hello", "world"), DeviceOutputResult.UNVERIFIED)


def test_unity_output_parser_is_unverified_without_any_output():
    output = DeviceOutputParserUnity(make_opts()).parse(FakeSerial([]))

    assert output == DeviceOutput((), DeviceOutputResult.UNVERIFIED)


def test_unity_output_parser_fails_without_summary_when_explicitly_requested():
    output = DeviceOutputParserUnity(
        make_opts(parser=DeviceOutputParserType.UNITY)
    ).parse(FakeSerial([b"hello\n"]))

    assert output == DeviceOutput(("hello",), DeviceOutputResult.FAIL)


def test_unity_output_parser_rejects_different_frame_tokens():
    with pytest.raises(ValueError, match="does not match the compiled tests"):
        DeviceOutputParserUnity(
            make_opts(framed_output_opts=DeviceOutputFrameOpts(token="41"))
        ).parse(
            FakeSerial(
                [
                    b"=== ottu begin 41 ===\n",
                    b"6 Tests 0 Failures 0 Ignored\n",
                    b"=== ottu end 42 ===\n",
                ]
            )
        )


def test_unity_output_parser_skips_the_output_of_an_earlier_run():
    output = DeviceOutputParserUnity(
        make_opts(framed_output_opts=DeviceOutputFrameOpts(token="41"))
    ).parse(
        FakeSerial(
            [
                b"=== ottu end 40 ===\n",
                b"=== ottu begin 41 ===\n",
                b"6 Tests 0 Failures 0 Ignored\n",
                b"=== ottu end 41 ===\n",
            ]
        )
    )

    assert output.result is DeviceOutputResult.PASS


def test_unity_output_parser_rejects_output_of_an_earlier_run_only():
    with pytest.raises(ValueError, match="does not match the compiled tests"):
        DeviceOutputParserUnity(
            make_opts(framed_output_opts=DeviceOutputFrameOpts(token="41"))
        ).parse(FakeSerial([b"=== ottu end 40 ===\n"]))
