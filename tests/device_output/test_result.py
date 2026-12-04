"""Device output and result tests."""

from ottu.device_output import DeviceOutput


def test_device_output_has_no_result_by_default():
    assert DeviceOutput(("ready",)).result is None
