Backend file
============

A backend file defines how to build a test and program a device. It is YAML, and
is selected with the ``backend`` key of the :doc:`project file <project-file>`.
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
   * - ``build``
     - string or list of strings
     - Command that builds the test. Run once, never retried.
   * - ``program``
     - string or list of strings
     - Command that programs the device. Retried when it fails.
   * - ``define_prefix``
     - string
     - Text written before every build definition. Default ``-D``.
   * - ``program_attempts``
     - integer, at least 1
     - Number of attempts of ``program``, with a pause of one second between
       them. Default ``3``.
   * - ``idle_timeout``
     - number of seconds, above 0
     - A command that prints nothing for this long is killed, and its step
       fails with a timeout. Any output restarts the wait, so a long build that
       keeps printing is not stopped. Default: no timeout.

At least one of ``build`` and ``program`` must be present. A string command is
split into arguments like a shell does. Other keys are ignored.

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
     - The build definitions, each preceded by ``define_prefix``. Empty for
       ``program``.

Alone in an argument, ``{defines}`` is replaced by one argument per definition;
inside a longer argument, the definitions are joined with spaces. A command
referring to a placeholder that is not available fails, and literal braces must
be doubled.

Build definitions
-----------------

ottu adds these to every build; they only reach the build when ``build`` uses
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

         build: arduino-cli compile -b {name} --build-property "compiler.cpp.extra_flags={defines}" {test_path}
         program: arduino-cli upload {test_path} -b {name} --port {address}

The ``debug`` backend does not need a toolchain:

.. code-block:: yaml

   build: sh -c 'echo build {device} {defines}'
   program: sh -c 'echo program {device}'
