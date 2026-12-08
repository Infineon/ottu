"""Tests for the loading of YAML configuration files."""

import pytest
from ottu.errors import OttuConfigError
from ottu.yaml_file import format_validation_error, load_yaml
from pydantic import BaseModel, ValidationError, model_validator


def test_load_yaml_reads_a_file(tmp_path):
    path = tmp_path / "file.yml"
    path.write_text("key: value\n", encoding="utf-8")

    assert load_yaml(path, "file") == {"key": "value"}


def test_load_yaml_reports_a_missing_file_with_its_path(tmp_path):
    path = tmp_path / "missing.yml"

    with pytest.raises(OttuConfigError, match="Cannot read the file") as error:
        load_yaml(path, "file")

    assert error.value.path == path
    assert str(error.value).startswith(f"{path}: ")


def test_load_yaml_reports_malformed_yaml(tmp_path):
    path = tmp_path / "file.yml"
    path.write_text("key: [1\n", encoding="utf-8")

    with pytest.raises(OttuConfigError, match="Invalid YAML in the file"):
        load_yaml(path, "file")


class Pair(BaseModel):
    low: int
    high: int

    @model_validator(mode="after")
    def _ordered(self):
        if self.low > self.high:
            raise ValueError("low must not be above high")
        return self


def validation_error(**values):
    with pytest.raises(ValidationError) as error:
        Pair(**values)
    return error.value


def test_format_validation_error_names_each_field_on_one_line():
    error = validation_error(low="x")

    assert format_validation_error(error) == (
        "low: Input should be a valid integer, unable to parse string as an "
        "integer; high: Field required"
    )


def test_format_validation_error_drops_the_value_error_prefix():
    error = validation_error(low=3, high=1)

    assert format_validation_error(error) == "file: low must not be above high"


def test_format_validation_error_can_leave_a_problem_without_a_field_unnamed():
    error = validation_error(low=3, high=1)

    assert format_validation_error(error, "") == "low must not be above high"
