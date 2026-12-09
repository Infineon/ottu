"""Backend definition and execution tests."""

import shlex
import subprocess
import sys
import time
from pathlib import Path

import psutil
import pytest
from ottu.backend.backend import Backend, BackendCmd, CommandRun
from ottu.backend.builtins import BACKEND_BUILTINS
from ottu.backend.result import BackendCmdOutput, BackendCmdResult
from ottu.device import Device, DeviceInput
from ottu.errors import OttuConfigError

RUN_KWARGS = {"cwd": None, "idle_timeout": None}


def completed(command, returncode=0, stdout=b"", timed_out=False):
    return CommandRun(stdout, returncode, timed_out)


def make_backend(**commands):
    """Build a backend from named commands, given as templates or settings."""
    return Backend.from_mapping(
        {
            name: command if isinstance(command, dict) else {"command": command}
            for name, command in commands.items()
        }
    )


def success(name, *lines):
    return BackendCmdOutput(name, lines, BackendCmdResult.SUCCESS, 0)


def failure(name, *lines, returncode=1):
    return BackendCmdOutput(name, lines, BackendCmdResult.FAILURE, returncode)


def timeout(name, *lines, returncode=-9):
    return BackendCmdOutput(name, lines, BackendCmdResult.TIMEOUT, returncode)


def recording_run(commands, *, with_kwargs=False):
    """Return a run_command that records each call and succeeds."""

    def run_command(command, **kwargs):
        commands.append((command, kwargs) if with_kwargs else command)
        return completed(command)

    return run_command


def failing_run(output, stage_to_fail=None, fail_from=None):
    """Return a run_command that fails with the given captured output.

    It fails every call, only the ``stage_to_fail``-th call, or every call from
    the ``fail_from``-th on.
    """
    calls = []

    def run_command(command, **kwargs):
        calls.append(command)
        if fail_from is not None:
            failing = len(calls) >= fail_from
        else:
            failing = stage_to_fail is None or len(calls) == stage_to_fail
        return completed(command, 1 if failing else 0, output if failing else b"")

    return run_command, calls


def run_failing(backend, run_command, sleeps=None):
    return run_backend(
        backend,
        "tests/hello-world.py",
        Device(name="uno"),
        run_command=run_command,
        sleep=sleeps.append if sleeps is not None else lambda delay: None,
    )


def run_backend(
    backend,
    test_path,
    device,
    *,
    run_command=CommandRun.run,
    defines=(),
    sleep=time.sleep,
    working_dir=None,
):
    outputs = []
    for command in backend:
        output = command.run(
            test_path,
            device,
            working_dir=working_dir,
            run_command=run_command,
            defines=defines,
            define_prefix=backend.define_prefix,
            sleep=sleep,
        )
        outputs.append(output)
        if output.result is not BackendCmdResult.SUCCESS:
            break
    return outputs


def test_backend_runs_rendered_commands():
    """A resolved device supplies values to backend commands."""
    backend = make_backend(
        build=["arduino-cli", "compile", "--device", "{device}"],
        program=["arduino-cli", "upload", "--name", "{name}"],
    )
    commands = []
    run_backend(
        backend,
        "tests/hello-world.py",
        Device(name="uno"),
        run_command=recording_run(commands, with_kwargs=True),
    )
    assert commands == [
        (
            ("arduino-cli", "compile", "--device", "uno"),
            RUN_KWARGS,
        ),
        (
            ("arduino-cli", "upload", "--name", "uno"),
            RUN_KWARGS,
        ),
    ]


@pytest.mark.parametrize(
    "test_path", ["tests/hello_world.ino", Path("tests/hello_world.ino")]
)
def test_backend_renders_test_path(test_path):
    """A backend command can receive the test path as a string or a Path."""
    backend = make_backend(build=["arduino-cli", "compile", "{test_path}"])
    commands = []
    run_backend(
        backend,
        test_path,
        Device(name="uno"),
        run_command=recording_run(commands),
    )

    assert commands == [("arduino-cli", "compile", "tests/hello_world.ino")]


def test_backend_run_returns_the_output_of_each_stage():
    backend = make_backend(build="gcc main.c", program="flash now")
    stdout = {"gcc": b"compiled\n", "flash": b"line 1\nflashed\n"}

    def run_command(command, **kwargs):
        return completed(command, stdout=stdout[command[0]])

    outputs = run_backend(
        backend,
        "check.py",
        Device(name="uno"),
        run_command=run_command,
    )

    assert outputs == [
        success("build", "compiled"),
        success("program", "line 1", "flashed"),
    ]


def test_backend_run_returns_only_the_stages_it_ran():
    backend = make_backend(program="flash now")

    outputs = run_backend(
        backend,
        "check.py",
        Device(name="uno"),
        run_command=recording_run([]),
    )

    assert outputs == [success("program")]


def test_backend_rejects_a_command_line_with_an_unbalanced_quote():
    with pytest.raises(OttuConfigError, match="not a valid command line") as error:
        make_backend(build="echo 'a")

    assert "No closing quotation" in str(error.value)
    assert "Backend command 'build'" in str(error.value)


def test_backend_rejects_unknown_command_settings():
    with pytest.raises(OttuConfigError) as error:
        make_backend(build={"command": "make", "retrys": 3, "idle_timout": 5})

    message = str(error.value)
    assert "Backend command 'build' has unknown setting(s): idle_timout, retrys." in (
        message
    )
    assert "command, status, retries, idle_timeout, extra_args" in message


@pytest.mark.parametrize(
    "template",
    [
        "echo {name}",
        "echo {device} {address} {test_path} {defines}",
        "echo {{literal}}",
        "echo {name!r} {name!s} {name!a}",
        "echo {name:>10}",
        "echo {name:{device}}",
        "echo --board={name}",
    ],
)
def test_backend_accepts_the_documented_placeholders(template):
    assert make_backend(build=template).commands[0].command[0] == "echo"


@pytest.mark.parametrize(
    ("template", "problem"),
    [
        ("echo {nme}", "unknown placeholder '{nme}'"),
        ("echo {name:{nme}}", "unknown placeholder '{nme}'"),
        ("echo {}", "positional placeholder '{}'"),
        ("echo {0}", "positional placeholder '{0}'"),
        ("echo {name.upper}", "placeholder '{name.upper}' is not supported"),
        ("echo {name[0]}", "placeholder '{name[0]}' is not supported"),
        ("echo {name!z}", "unknown conversion '!z'"),
        ("echo {", "Single '{' encountered"),
        ("echo }", "Single '}' encountered"),
    ],
)
def test_backend_rejects_placeholders_that_cannot_be_rendered(template, problem):
    with pytest.raises(OttuConfigError) as error:
        make_backend(build=template)

    assert f"Backend command 'build': {problem}" in str(error.value)
    assert f"(in {shlex.split(template)[1]!r})" in str(error.value)


def test_backend_lists_the_known_placeholders_for_an_unknown_one():
    with pytest.raises(OttuConfigError) as error:
        make_backend(build="echo {nme}")

    assert "{test_path}, {name}, {device}, {address}, {defines}" in str(error.value)


@pytest.mark.parametrize(
    "command",
    [
        {"command": ["tool", "{nme}"]},
        {"command": "tool", "extra_args": ["--board", "{nme}"]},
    ],
)
def test_backend_validates_every_argument_of_a_command(command):
    with pytest.raises(OttuConfigError, match="unknown placeholder '{nme}'"):
        make_backend(build=command)


def test_command_built_directly_is_validated_too():
    with pytest.raises(OttuConfigError, match="unknown placeholder '{x}'"):
        BackendCmd("build", ("tool", "{x}"), "building")


def test_command_needing_a_value_the_device_lacks_fails_without_running():
    backend = make_backend(build={"command": "tool {address}", "retries": 3})
    calls = []
    sleeps = []

    outputs = run_failing(
        backend, lambda command, **kwargs: calls.append(command), sleeps
    )

    assert outputs == [
        BackendCmdOutput(
            "build",
            (
                "No value for the placeholder {address}: "
                "the device does not provide it.",
            ),
            BackendCmdResult.FAILURE,
            BackendCmd.COMMAND_NOT_EXECUTABLE,
        )
    ]
    assert calls == []
    assert sleeps == []


def test_backend_loads_parametric_yaml(tmp_path):
    """YAML commands preserve placeholders until a device is supplied."""
    definition = tmp_path / "backend.yml"
    definition.write_text(
        """
build:
  command: arduino-cli compile --board {name}
program:
  command: [arduino-cli, upload, --port, '{address}']
""",
        encoding="utf-8",
    )

    backend = Backend.from_yaml(definition)

    assert backend.commands[0].command == (
        "arduino-cli",
        "compile",
        "--board",
        "{name}",
    )


def test_backend_parses_named_commands_in_yaml_order_and_creates_fresh_iterators():
    backend = Backend.from_mapping(
        {
            "prepare": {
                "command": ["prepare-tool", "--board", "{name}"],
                "status": "Preparing the board",
                "retries": 2,
                "idle_timeout": 10,
                "extra_args": ["--verbose"],
            },
            "start": {"command": "start-tool", "status": "Starting the board"},
        }
    )

    assert [command.name for command in backend] == ["prepare", "start"]
    assert [command.name for command in backend] == ["prepare", "start"]
    assert backend.commands[0].status == "Preparing the board"
    assert backend.commands[0].retries == 2
    assert backend.commands[0].idle_timeout == 10
    assert backend.commands[0].extra_args == ("--verbose",)


def test_debug_backend_echoes_device_commands():
    """The built-in debug backend renders and runs both backend steps."""
    backend = Backend.from_mapping(BACKEND_BUILTINS["debug"])
    commands = []

    run_backend(
        backend,
        "tests/test-device.py",
        Device(name="test-device"),
        run_command=recording_run(commands, with_kwargs=True),
    )

    assert commands == [
        (
            ("sh", "-c", "echo build test-device "),
            RUN_KWARGS,
        ),
        (
            ("sh", "-c", "echo program test-device"),
            RUN_KWARGS,
        ),
    ]


def test_debug_backend_echoes_the_build_defines():
    """The debug build shows the defines it would hand to a real compiler."""
    backend = Backend.from_mapping(BACKEND_BUILTINS["debug"])

    commands = run_commands(backend, DEFINES, Device(name="test-device"))

    assert commands[0] == (
        "sh",
        "-c",
        "echo build test-device "
        "-DOTTU_FRAMED_OUTPUT_ENABLED=1 -DOTTU_TEST_FRAME_TOKEN=abc",
    )
    assert commands[1] == ("sh", "-c", "echo program test-device")


def test_debug_backend_build_is_valid_shell_with_defines():
    """The rendered debug build runs in a shell and prints its defines."""
    backend = Backend.from_mapping(BACKEND_BUILTINS["debug"])
    command = run_commands(backend, DEFINES, Device(name="test-device"))[0]

    result = subprocess.run(
        ("sh", "-c", command[2]),
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == (
        "build test-device -DOTTU_FRAMED_OUTPUT_ENABLED=1 -DOTTU_TEST_FRAME_TOKEN=abc"
    )


def test_backend_can_omit_build():
    """A backend can provide only programming for prebuilt firmware."""
    backend = make_backend(program=["mpremote", "connect", "{name}", "run", "main.py"])
    commands = []

    run_backend(
        backend,
        "tests/hello-world.py",
        Device(name="uno"),
        run_command=recording_run(commands, with_kwargs=True),
    )

    assert [command.name for command in backend] == ["program"]
    assert commands == [
        (
            ("mpremote", "connect", "uno", "run", "main.py"),
            RUN_KWARGS,
        )
    ]


DEFINES = ["OTTU_FRAMED_OUTPUT_ENABLED=1", "OTTU_TEST_FRAME_TOKEN=abc"]


def run_commands(backend, defines=(), device=None):
    """Run a backend and return the rendered commands."""
    commands = []
    run_backend(
        backend,
        "tests/hello-world.py",
        device or Device(name="uno"),
        run_command=recording_run(commands),
        defines=defines,
    )
    return commands


def test_backend_splices_defines_when_alone_as_an_argument():
    """A lone {defines} argument becomes one argument per define."""
    backend = make_backend(build=["gcc", "{defines}", "main.c"])

    assert run_commands(backend, DEFINES) == [
        (
            "gcc",
            "-DOTTU_FRAMED_OUTPUT_ENABLED=1",
            "-DOTTU_TEST_FRAME_TOKEN=abc",
            "main.c",
        )
    ]


def test_backend_joins_defines_inside_an_argument():
    """{defines} inside a larger argument joins the defines with spaces."""
    backend = make_backend(build=["tool", "--flags={defines}"])

    assert run_commands(backend, DEFINES) == [
        (
            "tool",
            "--flags=-DOTTU_FRAMED_OUTPUT_ENABLED=1 -DOTTU_TEST_FRAME_TOKEN=abc",
        )
    ]


def test_backend_uses_its_define_prefix():
    backend = Backend.from_mapping(
        {"build": {"command": ["make", "{defines}"]}, "define_prefix": "DEFINES+="}
    )

    assert run_commands(backend, ["A=1"]) == [("make", "DEFINES+=A=1")]


def test_backend_can_use_an_empty_define_prefix():
    backend = Backend.from_mapping(
        {"build": {"command": ["make", "{defines}"]}, "define_prefix": ""}
    )

    assert run_commands(backend, ["A=1"]) == [("make", "A=1")]


def test_backend_ignores_defines_without_a_placeholder():
    """A build command without {defines} runs unchanged."""
    backend = make_backend(build=["gcc", "main.c"])

    assert run_commands(backend, DEFINES) == [("gcc", "main.c")]


def test_backend_renders_an_empty_placeholder_without_defines():
    spliced = make_backend(build=["gcc", "{defines}", "main.c"])
    joined = make_backend(build=["tool", "--flags={defines}"])

    assert run_commands(spliced) == [("gcc", "main.c")]
    assert run_commands(joined) == [("tool", "--flags=")]


def test_backend_expands_defines_for_any_command_that_uses_the_placeholder():
    backend = make_backend(build=["gcc", "{defines}"], program=["flash", "{defines}"])

    assert run_commands(backend, ["A=1"]) == [
        ("gcc", "-DA=1"),
        ("flash", "-DA=1"),
    ]


def test_backend_defaults_to_the_d_define_prefix():
    assert make_backend(build="gcc").define_prefix == "-D"


def test_backend_from_yaml_rejects_a_definition_that_is_not_a_mapping(tmp_path):
    definition = tmp_path / "backend.yml"
    definition.write_text("- build\n", encoding="utf-8")

    with pytest.raises(OttuConfigError, match="must be a mapping of named commands"):
        Backend.from_yaml(definition)


def test_backend_from_yaml_rejects_an_empty_definition(tmp_path):
    definition = tmp_path / "backend.yml"
    definition.write_text("", encoding="utf-8")

    with pytest.raises(OttuConfigError, match="at least one command"):
        Backend.from_yaml(definition)


def test_backend_loads_the_define_prefix_from_yaml(tmp_path):
    definition = tmp_path / "backend.yml"
    definition.write_text(
        "build:\n  command: make {defines}\ndefine_prefix: 'DEFINES+='\n",
        encoding="utf-8",
    )

    backend = Backend.from_yaml(definition)

    assert backend.define_prefix == "DEFINES+="
    assert run_commands(backend, ["A=1"]) == [("make", "DEFINES+=A=1")]


def test_backend_rejects_a_non_string_define_prefix():
    with pytest.raises(ValueError, match="define_prefix"):
        Backend.from_mapping({"build": {"command": "gcc"}, "define_prefix": 1})


def test_arduino_cli_backend_passes_defines_as_extra_flags():
    """The built-in arduino-cli build gets the defines as one build property."""
    backend = Backend.from_name("arduino-cli")
    device = Device.from_input(DeviceInput(name="uno", address="/dev/ttyUSB0"))

    commands = run_commands(backend, DEFINES, device)

    assert commands[0] == (
        "arduino-cli",
        "compile",
        "-b",
        "uno",
        "--verbose",
        "--build-property",
        "compiler.cpp.extra_flags="
        "-DOTTU_FRAMED_OUTPUT_ENABLED=1 -DOTTU_TEST_FRAME_TOKEN=abc",
        "tests/hello-world.py",
    )


def test_arduino_cli_backend_stops_a_command_that_goes_silent():
    """Its build is verbose, so it keeps printing while it works."""
    backend = Backend.from_name("arduino-cli")
    device = Device.from_input(DeviceInput(name="uno", address="/dev/ttyUSB0"))
    commands = []

    run_backend(
        backend,
        "tests/hello-world.py",
        device,
        run_command=recording_run(commands, with_kwargs=True),
    )

    assert [kwargs["idle_timeout"] for _, kwargs in commands] == [20, 20]
    assert "--verbose" in commands[0][0]


def test_failed_build_is_returned_with_its_output_and_return_code():
    backend = make_backend(build="gcc main.c")
    run_command, _ = failing_run(b"main.c:3: error: expected ';'\nBuild failed\n")

    outputs = run_failing(backend, run_command)

    assert outputs == [
        failure("build", "main.c:3: error: expected ';'", "Build failed")
    ]


def test_failed_command_does_not_raise():
    backend = make_backend(build="gcc main.c", program="flash now")
    run_command, _ = failing_run(b"boom\n")

    assert run_failing(backend, run_command) == [failure("build", "boom")]


def test_failed_command_keeps_its_real_return_code():
    backend = make_backend(build="gcc main.c")

    def run_command(command, **kwargs):
        return completed(command, 127, b"not found\n")

    assert run_failing(backend, run_command) == [
        failure("build", "not found", returncode=127)
    ]


def test_failed_program_step_is_returned_after_the_successful_build():
    backend = make_backend(
        build="gcc main.c", program={"command": "flash now", "retries": 3}
    )
    run_command, calls = failing_run(b"no device found\n", fail_from=2)

    outputs = run_failing(backend, run_command)

    assert outputs == [
        success("build"),
        failure("program", "no device found"),
    ]
    assert calls == [("gcc", "main.c")] + [("flash", "now")] * 3


def test_program_step_is_retried_until_it_succeeds():
    backend = make_backend(
        build="gcc main.c", program={"command": "flash now", "retries": 3}
    )
    run_command, calls = failing_run(b"usb glitch\n", stage_to_fail=2)
    sleeps = []

    outputs = run_failing(backend, run_command, sleeps)

    assert calls == [("gcc", "main.c"), ("flash", "now"), ("flash", "now")]
    assert sleeps == [BackendCmd.RETRY_DELAY_SECONDS]
    assert outputs == [success("build"), success("program")]


def test_program_step_gives_up_after_the_configured_attempts():
    backend = make_backend(program={"command": "flash now", "retries": 2})
    run_command, calls = failing_run(b"no device found\n")
    sleeps = []

    outputs = run_failing(backend, run_command, sleeps)

    assert outputs == [failure("program", "no device found")]
    assert calls == [("flash", "now")] * 2
    assert sleeps == [BackendCmd.RETRY_DELAY_SECONDS]


def test_program_step_can_be_attempted_only_once():
    backend = make_backend(program={"command": "flash now", "retries": 1})
    run_command, calls = failing_run(b"no device found\n")
    sleeps = []

    outputs = run_failing(backend, run_command, sleeps)

    assert outputs == [failure("program", "no device found")]
    assert calls == [("flash", "now")]
    assert sleeps == []


def test_command_whose_tool_does_not_exist_fails_with_127_and_is_not_retried():
    backend = make_backend(
        build={"command": "missing-tool --flag", "retries": 3}, program="flash now"
    )
    calls = []
    sleeps = []

    def run_command(command, **kwargs):
        calls.append(command)
        raise FileNotFoundError(2, "No such file or directory", command[0])

    outputs = run_failing(backend, run_command, sleeps)

    assert outputs == [
        BackendCmdOutput(
            "build",
            ("Cannot run 'missing-tool': No such file or directory.",),
            BackendCmdResult.FAILURE,
            BackendCmd.COMMAND_NOT_FOUND,
        )
    ]
    assert BackendCmd.COMMAND_NOT_FOUND == 127
    assert calls == [("missing-tool", "--flag")]
    assert sleeps == []


def test_tool_that_exits_with_127_by_itself_is_still_retried():
    backend = make_backend(program={"command": "flash now", "retries": 2})
    calls = []

    def run_command(command, **kwargs):
        calls.append(command)
        return completed(command, returncode=127)

    outputs = run_failing(backend, run_command)

    assert [output.returncode for output in outputs] == [127]
    assert calls == [("flash", "now")] * 2


def test_command_that_cannot_be_executed_fails_with_126_and_is_retried():
    backend = make_backend(program={"command": "flash now", "retries": 3})
    attempts = []

    def run_command(command, **kwargs):
        attempts.append(command)
        if len(attempts) < 3:
            raise PermissionError(13, "Permission denied", command[0])
        return completed(command)

    sleeps = []

    outputs = run_failing(backend, run_command, sleeps)

    assert outputs == [success("program")]
    assert len(attempts) == 3
    assert sleeps == [BackendCmd.RETRY_DELAY_SECONDS] * 2


def test_command_that_never_becomes_executable_reports_126():
    backend = make_backend(program={"command": "flash now", "retries": 2})

    def run_command(command, **kwargs):
        raise PermissionError(13, "Permission denied", command[0])

    outputs = run_failing(backend, run_command)

    assert outputs == [
        BackendCmdOutput(
            "program",
            ("Cannot run 'flash': Permission denied.",),
            BackendCmdResult.FAILURE,
            BackendCmd.COMMAND_NOT_EXECUTABLE,
        )
    ]
    assert BackendCmd.COMMAND_NOT_EXECUTABLE == 126


def test_build_step_is_never_retried_and_skips_programming():
    backend = make_backend(build="gcc main.c", program="flash now")
    run_command, calls = failing_run(b"syntax error\n", stage_to_fail=1)
    sleeps = []

    outputs = run_failing(backend, run_command, sleeps)

    assert outputs == [failure("build", "syntax error")]
    assert calls == [("gcc", "main.c")]
    assert sleeps == []


def test_timed_out_build_is_returned_as_a_timeout_and_skips_programming():
    backend = make_backend(build="gcc main.c", program="flash now")
    calls = []

    def run_command(command, **kwargs):
        calls.append(command)
        return completed(command, -9, b"compiling\n", timed_out=True)

    outputs = run_failing(backend, run_command)

    assert outputs == [timeout("build", "compiling")]
    assert calls == [("gcc", "main.c")]


def test_timed_out_program_step_is_retried_like_a_failure():
    backend = make_backend(program={"command": "flash now", "retries": 2})
    runs = iter(
        [completed(("flash",), -9, b"hang\n", timed_out=True), completed(("flash",))]
    )
    sleeps = []

    outputs = run_failing(backend, lambda command, **kwargs: next(runs), sleeps)

    assert outputs == [success("program")]
    assert sleeps == [BackendCmd.RETRY_DELAY_SECONDS]


def test_backend_gives_its_idle_timeout_to_every_command():
    backend = Backend.from_mapping(
        {
            "build": {"command": "gcc main.c"},
            "program": {"command": "flash now"},
            "idle_timeout": 30,
        }
    )
    commands = []

    run_backend(
        backend,
        "check.py",
        Device(name="uno"),
        run_command=recording_run(commands, with_kwargs=True),
    )

    assert [kwargs for _, kwargs in commands] == [
        {"cwd": None, "idle_timeout": 30},
        {"cwd": None, "idle_timeout": 30},
    ]


def test_command_run_appends_run_time_extra_args_and_uses_the_working_dir(tmp_path):
    backend = make_backend(
        prepare={"command": ["tool", "--board", "{name}"], "extra_args": ["--yaml"]}
    )
    commands = []

    output = backend.commands[0].run(
        "tests/check.py",
        Device(name="uno"),
        working_dir=tmp_path,
        run_command=recording_run(commands, with_kwargs=True),
        extra_args=["--run-time"],
    )

    assert output == success("prepare")
    assert commands == [
        (
            ("tool", "--board", "uno", "--yaml", "--run-time"),
            {"cwd": tmp_path, "idle_timeout": None},
        )
    ]


@pytest.mark.parametrize("retries", [0, -1])
def test_command_rejects_fewer_than_one_attempt(retries):
    with pytest.raises(ValueError, match="at least 1"):
        BackendCmd("flash", ("flash", "now"), "Flashing", retries=retries)


def test_command_extra_args_are_rendered_and_command_retries_internally():
    backend = Backend.from_mapping(
        {
            "prepare": {
                "command": ["tool", "{defines}"],
                "extra_args": ["--device", "{device}"],
                "status": "Preparing",
                "retries": 2,
                "idle_timeout": 30,
            }
        }
    )
    commands = []
    runs = iter([completed(("tool",), 1), completed(("tool",))])
    sleeps = []

    output = backend.commands[0].run(
        "tests/check.py",
        Device(name="uno"),
        run_command=lambda command, **kwargs: (
            commands.append((command, kwargs)) or next(runs)
        ),
        defines=["FLAG=1"],
        sleep=sleeps.append,
    )

    assert output.result is BackendCmdResult.SUCCESS
    assert commands == [
        (
            ("tool", "-DFLAG=1", "--device", "uno"),
            {"cwd": None, "idle_timeout": 30},
        ),
        (
            ("tool", "-DFLAG=1", "--device", "uno"),
            {"cwd": None, "idle_timeout": 30},
        ),
    ]
    assert sleeps == [BackendCmd.RETRY_DELAY_SECONDS]


def test_command_is_attempted_once_by_default():
    assert make_backend(build="gcc").commands[0].retries == 1


def test_command_loads_retries_and_status_from_yaml(tmp_path):
    path = tmp_path / "backend.yaml"
    path.write_text(
        "flash:\n  command: flash now\n  retries: 5\n  status: Flashing\n",
        encoding="utf-8",
    )

    command = Backend.from_yaml(path).commands[0]

    assert (command.name, command.status, command.retries) == ("flash", "Flashing", 5)


def test_command_status_defaults_to_its_name():
    assert make_backend(flash="flash now").commands[0].status == "flash"


@pytest.mark.parametrize("retries", [0, -1, "3", 1.5, True])
def test_backend_rejects_invalid_retries(retries):
    with pytest.raises(ValueError, match="retries"):
        make_backend(flash={"command": "flash now", "retries": retries})


@pytest.mark.parametrize("extra_args", ["--verbose", [1], 3])
def test_backend_rejects_invalid_extra_args(extra_args):
    with pytest.raises(ValueError, match="extra_args"):
        make_backend(flash={"command": "flash now", "extra_args": extra_args})


def test_backend_rejects_a_non_string_status():
    with pytest.raises(ValueError, match="status"):
        make_backend(flash={"command": "flash now", "status": 1})


@pytest.mark.parametrize("command", ["gcc main.c", ["gcc", "main.c"], None])
def test_backend_requires_each_command_to_be_a_mapping(command):
    with pytest.raises(ValueError, match="must be a mapping"):
        Backend.from_mapping({"build": command})


def test_backend_has_no_idle_timeout_by_default():
    assert make_backend(build="gcc").commands[0].idle_timeout is None


@pytest.mark.parametrize("seconds", [30, 0.5])
def test_backend_loads_the_idle_timeout(seconds):
    backend = Backend.from_mapping(
        {"build": {"command": "gcc"}, "idle_timeout": seconds}
    )

    assert backend.commands[0].idle_timeout == seconds


def test_command_idle_timeout_overrides_the_backend_default():
    backend = Backend.from_mapping(
        {
            "build": {"command": "gcc", "idle_timeout": 5},
            "program": {"command": "flash"},
            "idle_timeout": 30,
        }
    )

    assert [command.idle_timeout for command in backend] == [5, 30]


@pytest.mark.parametrize("seconds", [0, -1, "30", True, [1]])
def test_backend_rejects_an_invalid_idle_timeout(seconds):
    with pytest.raises(ValueError, match="idle_timeout"):
        Backend.from_mapping({"build": {"command": "gcc"}, "idle_timeout": seconds})


def test_cmd_output_keeps_the_name_lines_and_return_code():
    output = BackendCmdOutput.from_output("build", b"\nfirst\nsecond\n\n", 2)

    assert output == failure("build", "first", "second", returncode=2)


@pytest.mark.parametrize(
    ("returncode", "result"),
    [
        (0, BackendCmdResult.SUCCESS),
        (1, BackendCmdResult.FAILURE),
        (127, BackendCmdResult.FAILURE),
        (-9, BackendCmdResult.FAILURE),
    ],
)
def test_cmd_output_result_is_success_only_for_a_zero_return_code(returncode, result):
    output = BackendCmdOutput.from_output("build", b"", returncode)

    assert output.result is result
    assert output.returncode == returncode


@pytest.mark.parametrize("captured", [None, b"", "  \n"])
def test_cmd_output_without_output_has_no_lines(captured):
    assert BackendCmdOutput.from_output("build", captured, 0).lines == ()


def test_cmd_output_decodes_invalid_bytes_and_accepts_text():
    assert BackendCmdOutput.from_output("build", b"bad \xff byte", 1).lines == (
        "bad \ufffd byte",
    )
    assert BackendCmdOutput.from_output("build", "already text\n", 1).lines == (
        "already text",
    )


def test_cmd_output_of_a_killed_command_is_a_timeout_whatever_its_return_code():
    output = BackendCmdOutput.from_output("build", b"partial\n", -9, timed_out=True)

    assert output == timeout("build", "partial")


def python_command(code):
    return [sys.executable, "-u", "-c", code]


# The idle clock starts when the command launches, so the limit must outlast a
# slow interpreter start-up on a loaded machine.
IDLE_LIMIT = 2.0


def test_command_run_captures_output_and_return_code():
    run = CommandRun.run(python_command("import sys; print('boom'); sys.exit(3)"))

    assert run == CommandRun(b"boom\n", 3, False)


def test_command_run_kills_a_silent_command_and_keeps_its_output():
    run = CommandRun.run(
        python_command("import time; print('start'); time.sleep(30)"),
        idle_timeout=IDLE_LIMIT,
    )

    assert run.timed_out
    assert run.stdout == b"start\n"
    assert run.returncode != 0


def test_command_run_does_not_stop_a_slow_command_that_keeps_printing():
    # It runs for longer than the idle limit, but is never silent for that long.
    run = CommandRun.run(
        python_command(
            "import time, sys\n"
            "for _ in range(12):\n"
            "    sys.stdout.write('.'); sys.stdout.flush(); time.sleep(0.25)\n"
        ),
        idle_timeout=IDLE_LIMIT,
    )

    assert not run.timed_out
    assert run.returncode == 0
    assert run.stdout == b"." * 12


def test_command_run_without_idle_timeout_waits_for_a_silent_command():
    run = CommandRun.run(python_command("import time; time.sleep(1); print('done')"))

    assert run == CommandRun(b"done\n", 0, False)


def process_is_running(pid):
    try:
        return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


def test_command_run_kills_the_processes_the_command_started():
    child = "import time; time.sleep(30)"
    run = CommandRun.run(
        python_command(
            "import subprocess, sys, time\n"
            f"child = subprocess.Popen([sys.executable, '-c', {child!r}])\n"
            "print(child.pid)\n"
            "time.sleep(30)\n"
        ),
        idle_timeout=IDLE_LIMIT,
    )

    child_pid = int(run.stdout)
    assert run.timed_out
    deadline = time.monotonic() + 5
    while process_is_running(child_pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not process_is_running(child_pid)


def test_kill_ignores_a_process_that_already_ended():
    process = subprocess.Popen(python_command("pass"))
    process.wait()

    CommandRun._kill(process)


def test_backend_rejects_empty_definition():
    """A backend must provide at least one executable command."""
    with pytest.raises(ValueError, match="at least one command"):
        Backend.from_mapping({})


@pytest.mark.parametrize("command", ["", [1], None, 5, b"gcc"])
def test_backend_rejects_invalid_command(command):
    """Backend commands must contain string arguments."""
    with pytest.raises(ValueError, match="must contain a command"):
        make_backend(build=command)


def test_backend_requires_a_command_key():
    with pytest.raises(ValueError, match="must contain a command"):
        make_backend(build={"status": "Building"})


def test_backend_loads_builtin():
    """A built-in backend can be selected by name."""
    backend = Backend.from_name("debug")

    assert backend.commands[0].command == ("sh", "-c", "echo build {device} {defines}")


def test_backend_loads_default_without_project_root():
    backend = Backend.load()

    assert backend.commands[0].command == ("sh", "-c", "echo build {device} {defines}")


def test_backend_loads_project_yaml(tmp_path):
    """A backend reference can point to a project-local YAML file."""
    (tmp_path / ".ottu").write_text(
        "version: 1\nbackend: custom.yml\n",
        encoding="utf-8",
    )
    definition = tmp_path / "custom.yml"
    definition.write_text(
        "program:\n  command: echo program {device}\n", encoding="utf-8"
    )

    backend = Backend.load(project_root=tmp_path)

    assert backend.commands[0].command == ("echo", "program", "{device}")


def test_backend_rejects_unknown_source():
    """Unknown backend references fail with a useful error."""
    with pytest.raises(ValueError, match="Unknown backend 'missing'") as error:
        Backend.from_name("missing")

    assert "not a built-in backend (arduino-cli, debug)" in str(error.value)


def test_backend_load_names_the_setting_and_where_it_looked(tmp_path):
    ottu_file = tmp_path / ".ottu"
    ottu_file.write_text("version: 1\nbackend: nope.yml\n", encoding="utf-8")

    with pytest.raises(OttuConfigError) as error:
        Backend.load(tmp_path)

    assert error.value.path == ottu_file
    assert str(error.value) == (
        f"{ottu_file}: Unknown backend 'nope.yml': it is not a built-in backend "
        f"(arduino-cli, debug) and no backend file {tmp_path / 'nope.yml'} exists "
        "(the 'backend' setting)."
    )


def test_backend_from_yaml_names_the_file_of_an_invalid_command(tmp_path):
    definition = tmp_path / "backend.yml"
    definition.write_text("build:\n  command: x\n  retries: 0\n", encoding="utf-8")

    with pytest.raises(OttuConfigError) as error:
        Backend.from_yaml(definition)

    assert str(error.value) == (
        f"{definition}: Backend command 'build' retries must be a positive integer."
    )


def test_backend_from_mapping_does_not_invent_a_file():
    with pytest.raises(OttuConfigError) as error:
        make_backend(build={"command": "x", "idle_timeout": -1})

    assert error.value.path is None
    assert str(error.value) == (
        "Backend command 'build' idle_timeout must be a positive number."
    )


def test_backend_names_a_wrong_default_idle_timeout_without_nested_quotes():
    with pytest.raises(OttuConfigError) as error:
        Backend.from_mapping({"idle_timeout": "soon", "build": {"command": "x"}})

    assert str(error.value) == "Backend idle_timeout must be a positive number."
