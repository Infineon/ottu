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


def load_model(model: type[Model], path: str | Path, description: str) -> Model:
    """Load a YAML file into a model, reporting every invalid field."""
    value = load_yaml(path, description)
    try:
        return model.model_validate(value)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in problem['loc']) or 'file'}: "
            f"{problem['msg']}"
            for problem in error.errors()
        )
        raise OttuConfigError(f"Invalid {description}: {problems}", path) from error
