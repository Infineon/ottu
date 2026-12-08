"""Loading of the YAML files that configure ottu."""

from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from .errors import OttuConfigError

Model = TypeVar("Model", bound=BaseModel)


def load_yaml(path: str | Path, description: str) -> Any:
    """Read a YAML file, reporting an unreadable or malformed one as a config error."""
    try:
        with Path(path).open(encoding="utf-8") as file:
            return yaml.safe_load(file)
    except OSError as error:
        raise OttuConfigError(
            f"Cannot read the {description}: {error.strerror or error}.", path
        ) from error
    except yaml.YAMLError as error:
        message = f"Invalid YAML in the {description}: {error}"
        raise OttuConfigError(message, path) from error


def format_validation_error(error: ValidationError, root: str = "file") -> str:
    """Describe every invalid field of a pydantic error on one line.

    ``root`` names a problem that is not about one field.
    """
    problems = []
    for problem in error.errors():
        location = ".".join(str(part) for part in problem["loc"]) or root
        message = problem["msg"].removeprefix("Value error, ")
        problems.append(f"{location}: {message}" if location else message)
    return "; ".join(problems)


def load_model(model: type[Model], path: str | Path, description: str) -> Model:
    """Load a YAML file into a model, reporting every invalid field."""
    value = load_yaml(path, description)
    try:
        return model.model_validate(value)
    except ValidationError as error:
        problems = format_validation_error(error)
        raise OttuConfigError(f"Invalid {description}: {problems}", path) from error
