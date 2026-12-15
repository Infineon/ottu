"""Device output framing tests."""

from re import compile as compile_regex

import pytest
from ottu.device_output import DeviceOutputFrame, DeviceOutputFrameOpts

ENABLED = "OTTU_FRAMED_OUTPUT_ENABLED=1"


def test_frame_opts_generate_a_token_by_default():
    opts = DeviceOutputFrameOpts()

    assert opts.token is not None
    assert opts.default_markers


def test_frame_opts_generate_a_different_token_each_time():
    assert DeviceOutputFrameOpts().token != DeviceOutputFrameOpts().token


def test_frame_opts_run_without_a_token_when_passed_none():
    opts = DeviceOutputFrameOpts(token=None)

    assert opts.token is None
    assert opts.default_markers


@pytest.mark.parametrize(
    "markers",
    [
        {"begin_marker": compile_regex(r"\s*<<< begin >>>\s*")},
        {"end_marker": compile_regex(r"\s*<<< end >>>\s*")},
    ],
)
def test_frame_opts_drop_token_with_custom_markers(markers):
    opts = DeviceOutputFrameOpts(token="abc", **markers)

    assert not opts.default_markers
    assert opts.token is None


def test_frame_opts_keep_token_with_default_markers():
    assert DeviceOutputFrameOpts(token="abc").token == "abc"


def test_default_markers_are_detected():
    assert DeviceOutputFrameOpts().default_markers


def test_token_does_not_affect_frame_opts_equality():
    assert DeviceOutputFrameOpts(token="a") == DeviceOutputFrameOpts(token="b")


@pytest.mark.parametrize("token", ["42", "abc-123", "a_b.c", "77f0a375-0f49-4949"])
def test_frame_opts_accept_bare_word_tokens(token):
    assert DeviceOutputFrameOpts(token=token).token == token


@pytest.mark.parametrize("token", ["has space", 'a"b', "a;b", "$(x)", "", "a=b"])
def test_frame_opts_reject_tokens_that_are_not_bare_words(token):
    with pytest.raises(ValueError, match="bare word"):
        DeviceOutputFrameOpts(token=token)


def test_custom_markers_drop_a_token_without_validating_it():
    opts = DeviceOutputFrameOpts(
        begin_marker=compile_regex(r"\s*<<< begin >>>\s*"), token="has space"
    )

    assert opts.token is None


@pytest.mark.parametrize(
    "line",
    [
        "=== ottu begin ===",
        "=== ottu begin abc ===",
        "  === ottu begin  abc  ===  ",
        "=== ottu begin 77f0a375-0f49-4949-98ec-2194c1335022 ===",
    ],
)
def test_default_begin_marker_accepts_the_library_format(line):
    assert DeviceOutputFrameOpts.DEFAULT_BEGIN_MARKER.fullmatch(line) is not None


@pytest.mark.parametrize(
    "line",
    ["=== ottu begin", "=== ottu begin abc", "=== ottu end ===", "ottu begin ==="],
)
def test_default_begin_marker_rejects_other_lines(line):
    assert DeviceOutputFrameOpts.DEFAULT_BEGIN_MARKER.fullmatch(line) is None


def test_default_end_marker_reads_the_token():
    match = DeviceOutputFrameOpts.DEFAULT_END_MARKER.fullmatch("=== ottu end abc ===")

    assert match is not None
    assert match.group(1) == "abc"


def test_target_build_args_only_enables_without_a_token():
    assert DeviceOutputFrameOpts.target_build_args(
        DeviceOutputFrameOpts(token=None)
    ) == [ENABLED]


def test_target_build_args_includes_token():
    assert DeviceOutputFrameOpts.target_build_args(
        DeviceOutputFrameOpts(token="abc-123")
    ) == [
        ENABLED,
        "OTTU_TEST_FRAME_TOKEN=abc-123",
    ]


def test_target_build_args_includes_only_non_default_markers():
    opts = DeviceOutputFrameOpts(
        begin_marker=compile_regex(r"\s*<<< begin >>>(?:\s+(\S+))?\s*"),
    )

    assert DeviceOutputFrameOpts.target_build_args(opts) == [
        ENABLED,
        'OTTU_TEST_FRAME_START="<<< begin >>>"',
    ]


def test_target_build_args_omits_token_with_custom_markers():
    opts = DeviceOutputFrameOpts(
        begin_marker=compile_regex(r"\s*<<< begin >>>\s*"),
        end_marker=compile_regex(r"\s*<<< end >>>(?:\s+(\S+))?\s*"),
        token="t",
    )

    assert DeviceOutputFrameOpts.target_build_args(opts) == [
        ENABLED,
        'OTTU_TEST_FRAME_START="<<< begin >>>"',
        'OTTU_TEST_FRAME_END="<<< end >>>"',
    ]


def test_target_build_args_escapes_c_string_values():
    opts = DeviceOutputFrameOpts(end_marker=compile_regex(r"\s*say \"hi\"\s*"))

    assert DeviceOutputFrameOpts.target_build_args(opts) == [
        ENABLED,
        r'OTTU_TEST_FRAME_END="say \"hi\""',
    ]


def test_target_build_args_rejects_marker_that_is_not_plain_text():
    opts = DeviceOutputFrameOpts(begin_marker=compile_regex(r"=== \w+ ==="))

    with pytest.raises(ValueError, match="not plain text"):
        DeviceOutputFrameOpts.target_build_args(opts)


def feed_all(frame, lines):
    for line in lines:
        frame.feed(line)
    return frame


def token_frame(token="abc"):
    return DeviceOutputFrame(DeviceOutputFrameOpts(token=token))


def fed(lines, *opts):
    """Feed lines to a frame built with the given options, or the defaults."""
    return feed_all(DeviceOutputFrame(*opts), lines)


def test_frame_uses_given_options():
    opts = DeviceOutputFrameOpts()

    assert DeviceOutputFrame(opts).opts is opts


def test_frame_defaults_to_new_options_with_their_own_token():
    first = DeviceOutputFrame().opts
    second = DeviceOutputFrame().opts

    assert first is not second
    assert first.token is not None
    assert second.token is not None
    assert first.token != second.token


def test_frame_has_no_options_when_unframed():
    assert DeviceOutputFrame(None).opts is None


def test_frame_without_markers_keeps_every_line():
    frame = fed(["boot", "ready"])

    assert frame.lines == ("boot", "ready")
    assert not frame.begun
    assert not frame.ended
    assert not frame.truncated


def test_frame_is_unframed_when_options_are_none():
    frame = fed(["boot", "=== ottu begin ===", "=== ottu end ===", "late"], None)

    assert frame.lines == ("boot", "=== ottu begin ===", "=== ottu end ===", "late")
    assert not frame.begun
    assert not frame.ended
    assert not frame.truncated


def test_frame_discards_output_before_begin_marker():
    frame = fed(
        ["boot", "=== ottu begin 7 ===", "ready", "=== ottu end 7 ===", "late"],
        DeviceOutputFrameOpts(token="7"),
    )

    assert frame.lines == ("ready",)
    assert frame.begun
    assert frame.ended
    assert not frame.truncated


def test_frame_ignores_lines_after_end_marker():
    frame = fed(["ready", "=== ottu end ===", "late"])

    assert frame.lines == ("ready",)
    assert frame.ended


def test_frame_is_truncated_without_end_marker():
    frame = fed(["=== ottu begin ===", "ready"])

    assert frame.lines == ("ready",)
    assert frame.truncated


def test_frame_rejects_different_tokens():
    with pytest.raises(ValueError, match="does not match the compiled tests"):
        fed(
            ["=== ottu begin 1 ===", "=== ottu end 2 ==="],
            DeviceOutputFrameOpts(token="1"),
        )


def test_frame_accepts_token_on_one_side_only():
    frame = fed(
        ["=== ottu begin 1 ===", "ready", "=== ottu end ==="],
        DeviceOutputFrameOpts(token="1"),
    )

    assert frame.lines == ("ready",)


def test_frame_reads_token_from_begin_marker():
    frame = feed_all(token_frame("abc-123"), ["=== ottu begin abc-123 ===", "ready"])

    assert frame.begin_token == "abc-123"
    assert frame.lines == ("ready",)


def test_frame_accepts_matching_end_token():
    frame = feed_all(
        token_frame(),
        ["=== ottu begin abc ===", "ready", "=== ottu end abc ==="],
    )

    assert frame.ended
    assert frame.lines == ("ready",)


def test_frame_rejects_end_token_different_from_begin_token():
    frame = token_frame("abc")

    with pytest.raises(ValueError, match="does not match the compiled tests"):
        feed_all(frame, ["=== ottu begin abc ===", "=== ottu end xyz ==="])


def test_frame_skips_markers_of_an_earlier_run_before_the_begin_marker():
    frame = feed_all(
        token_frame("abc"),
        [
            "tail of the old run",
            "=== ottu end old ===",
            "=== ottu begin old ===",
            "old output",
            "=== ottu end old ===",
            "=== ottu begin abc ===",
            "ready",
            "=== ottu end abc ===",
        ],
    )

    assert frame.lines == ("ready",)
    assert frame.ended
    frame.verify_current()


def test_frame_verify_current_rejects_markers_of_an_earlier_run_only():
    frame = feed_all(token_frame("abc"), ["=== ottu end old ==="])

    assert not frame.ended
    with pytest.raises(ValueError, match="token old does not match abc"):
        frame.verify_current()


def test_frame_verify_current_rejects_matching_markers_with_wrong_options_token():
    frame = feed_all(
        token_frame("abc"), ["=== ottu begin xyz ===", "=== ottu end xyz ==="]
    )

    with pytest.raises(ValueError, match="does not match the compiled tests"):
        frame.verify_current()


def test_frame_verify_current_accepts_output_without_markers():
    token_frame("abc").verify_current()


def test_frame_rejects_end_token_of_an_earlier_run_after_begin():
    frame = token_frame("abc")

    with pytest.raises(ValueError, match="does not match the compiled tests"):
        feed_all(frame, ["=== ottu begin abc ===", "=== ottu end old ==="])


def test_frame_rejects_end_token_without_begin_token():
    frame = token_frame("abc")

    with pytest.raises(ValueError, match="does not match the compiled tests"):
        feed_all(frame, ["=== ottu begin ===", "ready", "=== ottu end xyz ==="])


def test_frame_accepts_token_on_only_one_marker():
    frame = feed_all(
        token_frame(), ["=== ottu begin abc ===", "ready", "=== ottu end ==="]
    )

    assert frame.ended


def test_frame_accepts_markers_without_tokens():
    frame = feed_all(token_frame(), ["=== ottu begin ===", "ok", "=== ottu end ==="])

    assert frame.begin_token is None
    assert frame.ended


def test_frame_skips_token_checks_without_a_token():
    frame = feed_all(
        DeviceOutputFrame(DeviceOutputFrameOpts(token=None)),
        ["=== ottu begin abc ===", "=== ottu end xyz ==="],
    )

    assert frame.begin_token is None
    assert frame.ended


def test_frame_does_not_recognize_a_token_after_the_closing_equals():
    """The target library puts the token before the closing ===."""
    frame = feed_all(token_frame(), ["=== ottu begin === abc", "ready"])

    assert not frame.begun
    assert frame.lines == ("=== ottu begin === abc", "ready")


def test_frame_skips_token_checks_with_custom_markers():
    opts = DeviceOutputFrameOpts(
        begin_marker=compile_regex(r"\s*<<< begin (\S+)\s*"),
        end_marker=compile_regex(r"\s*<<< end (\S+)\s*"),
    )

    frame = feed_all(DeviceOutputFrame(opts), ["<<< begin a", "<<< end b"])

    assert frame.begin_token is None
    assert frame.ended


def test_markers_built_from_the_build_define_are_recognized():
    """The token that goes into the build is the one the frame accepts."""
    opts = DeviceOutputFrameOpts()
    define = DeviceOutputFrameOpts.target_build_args(opts)[1]
    token = define.removeprefix("OTTU_TEST_FRAME_TOKEN=")

    frame = feed_all(
        DeviceOutputFrame(opts),
        [
            "boot noise",
            f"=== ottu begin {token} ===",
            "6 Tests 0 Failures 0 Ignored",
            f"=== ottu end {token} ===",
        ],
    )

    assert frame.begun
    assert frame.ended
    assert frame.begin_token == token
    assert frame.lines == ("6 Tests 0 Failures 0 Ignored",)
