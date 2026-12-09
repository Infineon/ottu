"""Project configuration loaded from the ``.ottu`` file."""

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ottu.yaml_file import load_model


class ProjectConfig(BaseModel):
    """Validated contents of a ``.ottu`` project file."""

    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    test_dirs: list[str] = Field(default_factory=lambda: ["test", "tests"])
    test_include_patterns: list[str] = Field(default_factory=lambda: ["**/*"])
    test_exclude_patterns: list[str] = Field(default_factory=list)
    backend: str = Field(min_length=1)

    @field_validator("version", mode="before")
    @classmethod
    def _require_supported_version(cls, value: Any) -> Any:
        """Reject any version other than the integer 1 with a clear message."""
        if type(value) is not int or value != 1:
            raise ValueError(f"Unsupported .ottu schema version: {value}")
        return value

    @classmethod
    def default(cls) -> "ProjectConfig":
        """Return the configuration used when no project file exists."""
        return cls(version=1, backend="debug")

    @classmethod
    def from_file(cls, path: str | Path) -> "ProjectConfig":
        """Load and validate a ``.ottu`` file."""
        return load_model(cls, path, "project configuration")

    @classmethod
    def file_for(cls, project_root: str | Path | None) -> Path | None:
        """Return the ``.ottu`` file of a project root, or None without one."""
        if project_root is None:
            return None
        ottu_file = Path(project_root) / ".ottu"
        return ottu_file if ottu_file.is_file() else None

    @classmethod
    def from_project_root(cls, project_root: str | Path | None) -> "ProjectConfig":
        """Load the project configuration or return the default model."""
        ottu_file = cls.file_for(project_root)
        return cls.from_file(ottu_file) if ottu_file is not None else cls.default()
