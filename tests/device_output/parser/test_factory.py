"""Parser selection tests."""

import pytest
from ottu.device_output import (
    DeviceOutputOpts,
    DeviceOutputParserExpected,
    DeviceOutputParserFactory,
    DeviceOutputParserType,
    DeviceOutputParserUnity,
    DeviceOutputResult,
)

from .helpers import FakeSerial, make_opts


def test_create_gives_the_expected_parser_its_exp_file(tmp_path):
    (tmp_path / "check.py.exp").write_text("ready\n", encoding="utf-8")

    parser = DeviceOutputParserFactory.create(tmp_path / "check.py", make_opts())

    assert parser.expected_output_path == tmp_path / "check.py.exp"


def test_create_selects_expected_output_parser_for_exp_file(tmp_path):
    (tmp_path / "check.py.exp").write_text("ready\n", encoding="utf-8")

    parser = DeviceOutputParserFactory.create(tmp_path / "check.py", make_opts())
    output = parser.parse(FakeSerial([b"ready\n"]))

    assert type(parser) is DeviceOutputParserExpected
    assert output.result is DeviceOutputResult.PASS


def test_create_selects_unity_parser_without_exp_file(tmp_path):
    parser = DeviceOutputParserFactory.create(tmp_path / "check.py", make_opts())

    assert type(parser) is DeviceOutputParserUnity


def test_create_detects_unity_output_without_exp_file(tmp_path):
    parser = DeviceOutputParserFactory.create(tmp_path / "check.py", make_opts())

    output = parser.parse(FakeSerial([b"6 Tests 0 Failures 0 Ignored\n", b"OK\n"]))

    assert output.result is DeviceOutputResult.PASS


def test_create_leaves_other_output_unverified_without_exp_file(tmp_path):
    parser = DeviceOutputParserFactory.create(tmp_path / "check.py", make_opts())

    output = parser.parse(FakeSerial([b"ready\n"]))

    assert output.result is DeviceOutputResult.UNVERIFIED


def test_create_selects_unity_parser(tmp_path):
    parser = DeviceOutputParserFactory.create(
        tmp_path / "check.py", make_opts(parser=DeviceOutputParserType.UNITY)
    )

    assert type(parser) is DeviceOutputParserUnity


def test_create_selects_unity_parser_even_with_exp_file(tmp_path):
    (tmp_path / "check.py.exp").write_text("ready\n", encoding="utf-8")

    parser = DeviceOutputParserFactory.create(
        tmp_path / "check.py", make_opts(parser=DeviceOutputParserType.UNITY)
    )

    assert type(parser) is DeviceOutputParserUnity


def test_create_selects_expected_output_parser_explicitly(tmp_path):
    (tmp_path / "check.py.exp").write_text("ready\n", encoding="utf-8")

    parser = DeviceOutputParserFactory.create(
        tmp_path / "check.py", make_opts(parser=DeviceOutputParserType.EXP_MATCH)
    )

    assert type(parser) is DeviceOutputParserExpected


def test_create_rejects_explicit_expected_match_without_exp_file(tmp_path):
    with pytest.raises(FileNotFoundError, match="No expected-output file"):
        DeviceOutputParserFactory.create(
            tmp_path / "check.py", make_opts(parser=DeviceOutputParserType.EXP_MATCH)
        )


def test_create_uses_default_options_without_options(tmp_path):
    parser = DeviceOutputParserFactory.create(tmp_path / "check.py")

    assert type(parser) is DeviceOutputParserUnity
    assert parser.opts == DeviceOutputOpts()


def test_create_gives_each_default_parser_its_own_token(tmp_path):
    first = DeviceOutputParserFactory.create(tmp_path / "check.py")
    second = DeviceOutputParserFactory.create(tmp_path / "check.py")

    assert first.opts.framed_output_opts.token != second.opts.framed_output_opts.token
