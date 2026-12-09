"""Tests for the errors of ottu."""

from ottu.errors import OttuConfigError


def test_config_error_keeps_its_message_apart_from_the_path():
    error = OttuConfigError("bad value", "/p/.ottu")

    assert (error.message, error.path) == ("bad value", "/p/.ottu")
    assert str(error) == "/p/.ottu: bad value"


def test_with_path_names_the_file_of_an_error_that_names_none():
    error = OttuConfigError("bad value").with_path("/p/.ottu")

    assert str(error) == "/p/.ottu: bad value"
    assert error.path == "/p/.ottu"


def test_with_path_keeps_the_file_an_error_already_names():
    error = OttuConfigError("bad value", "/p/first.yml")

    assert error.with_path("/p/second.yml") is error


def test_with_path_without_a_file_changes_nothing():
    error = OttuConfigError("bad value")

    assert error.with_path(None) is error
