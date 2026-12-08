Backend file
============

A backend file defines an ordered sequence of commands to prepare a device for
testing. It is YAML, and is selected with the ``backend`` key of the
:doc:`project file <project-file>`.
The built-in backends have the same structure. See
:doc:`/user-guide/backends` for how to write one.

Keys
----

.. list-table::
   :header-rows: 1
   :widths: 20 25 55

   * - Key
     - Type
     - Description
   * - ``command``
     - string or list of strings
     - Required command template to execute.
   * - ``status``
     - string
     - Status of the test while the command is running. It is shown in the
       terminal and set as the status of the test report. Defaults to its name.
   * - ``retries``
     - integer, at least 1
     - Number of attempts for this command. Defaults to ``1``.
   * - ``idle_timeout``
     - number of seconds, above 0
     - Per-command idle timeout; overrides the backend-level default.
   * - ``extra_args``
     - list of strings
     - Additional arguments appended to the command.
   * - ``define_prefix``
     - string
     - Top-level option. Text written before every build definition. Default
       ``-D``.
   * - ``idle_timeout``
     - number of seconds, above 0
     - Top-level default idle timeout for commands. Commands that print nothing
       for this long are killed and fail with a timeout. Any output restarts
       the wait. Default: no timeout.

Every top-level key except ``define_prefix`` and ``idle_timeout`` names a
command, and its value must be a mapping with at least a ``command`` and only
the settings above; an unknown setting, such as a misspelled ``retries``, is an
error. Commands
run in declaration order. A command string is split into arguments like a
shell does. A failed command stops the sequence. Each command retries failures
and timeouts up to its configured attempt count, waiting one second between
attempts. A command whose tool does not exist fails at once, without retries.

Placeholders
------------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Placeholder
     - Value
   * - ``{test_path}``
     - Absolute path of the test file.
   * - ``{name}``
     - Name of the device. Only available for a device with a name.
   * - ``{device}``
     - Name of the device (empty if it has none).
   * - ``{address}``
     - Serial port of the device. Only available when the device has one.
   * - ``{defines}``
     - The build definitions, each preceded by ``define_prefix``.

Alone in an argument, ``{defines}`` is replaced by one argument per definition;
inside a longer argument, the definitions are joined with spaces. A placeholder
that is not in the table is rejected when the backend file is loaded, as are
positional ones (``{}``, ``{0}``) and attribute or index access
(``{name.upper}``). A command that uses ``{name}`` or ``{address}`` fails with
an ``ERROR`` for a device that does not have one. Literal braces must be
doubled.

Build definitions
-----------------

ottu adds these to every test; they only reach a command when it uses
``{defines}``:

``OTTU_FRAMED_OUTPUT_ENABLED=1``
   Output framing is enabled.

``OTTU_TEST_FRAME_TOKEN=<token>``
   A token, new for every run, to print in the output markers.

The target libraries read these definitions
(see :doc:`/user-guide/target-libraries`).

Built-in backends
-----------------

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         build:
           command: arduino-cli compile -b {name} --build-property "compiler.cpp.extra_flags={defines}" {test_path}
           status: Building
           idle_timeout: 20
         program:
           command: arduino-cli upload {test_path} -b {name} --port {address}
           status: Programming
           retries: 3
           idle_timeout: 20

The ``debug`` backend does not need a toolchain:

.. code-block:: yaml

   build:
     command: sh -c 'echo build {device} {defines}'
     status: Building
   program:
     command: sh -c 'echo program {device}'
     status: Programming
     retries: 3
