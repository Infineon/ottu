"""Helpers shared by the parser tests."""

from ottu.device_output import DeviceOutputOpts


class FakeSerial:
    def __init__(self, lines):
        self.lines = iter(lines)
        self.closed = False

    def readline(self):
        return next(self.lines, b"")

    def close(self):
        self.closed = True


def make_opts(**kwargs):
    return DeviceOutputOpts(idle_timeout=0, **kwargs)
