"""Built-in backend definitions shipped with Ottu."""

from typing import Any

BACKEND_BUILTINS: dict[str, dict[str, Any]] = {
    "arduino-cli": {
        "build": (
            "arduino-cli compile -b {name} --verbose"
            ' --build-property "compiler.cpp.extra_flags={defines}" {test_path}'
        ),
        "program": "arduino-cli upload {test_path} -b {name} --port {address} ",
        "idle_timeout": 20,
    },
    "debug": {
        "build": "sh -c 'echo build {device} {defines}'",
        "program": "sh -c 'echo program {device}'",
    },
}
