"""Device output options tests."""

from ottu.device_output import DeviceOutputFrameOpts, DeviceOutputOpts

ENABLED = "OTTU_FRAMED_OUTPUT_ENABLED=1"
DISABLED = "OTTU_FRAMED_OUTPUT_ENABLED=0"


def test_output_opts_with_default_values_are_equal():
    assert DeviceOutputOpts() == DeviceOutputOpts()


def test_output_opts_default_idle_timeout():
    assert DeviceOutputOpts().idle_timeout == 60.0


def test_each_output_opts_has_its_own_token():
    assert (
        DeviceOutputOpts().framed_output_opts.token
        != DeviceOutputOpts().framed_output_opts.token
    )


def test_target_build_args_disables_framing_without_framed_output_opts():
    assert DeviceOutputFrameOpts.target_build_args(None) == [DISABLED]
    assert DeviceOutputOpts(framed_output_opts=None).target_build_args() == [DISABLED]


def test_output_opts_include_their_token_in_the_build_args():
    opts = DeviceOutputOpts()
    token = opts.framed_output_opts.token

    assert opts.target_build_args() == [ENABLED, f"OTTU_TEST_FRAME_TOKEN={token}"]
