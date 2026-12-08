"""Tests for the loading of YAML configuration files."""

import pytest
from ottu.errors import OttuConfigError
from ottu.yaml_file import load_yaml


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
