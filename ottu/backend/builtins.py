"""Built-in backend definitions shipped with Ottu."""

from typing import Any

BACKEND_BUILTINS: dict[str, dict[str, Any]] = {
    "arduino-cli": {
        "build": {
            "command": (
                "arduino-cli compile -b {name} --verbose"
                ' --build-property "compiler.cpp.extra_flags={defines}" {test_path}'
            ),
            "status": "building",
            "idle_timeout": 20,
        },
        "program": {
            "command": "arduino-cli upload {test_path} -b {name} --port {address} ",
            "status": "programming",
            "retries": 3,
            "idle_timeout": 20,
        },
    },
    "debug": {
        "build": {
            "command": "sh -c 'echo build {device} {defines}'",
            "status": "building",
        },
        "program": {
            "command": "sh -c 'echo program {device}'",
            "status": "programming",
            "retries": 3,
        },
    },
}
