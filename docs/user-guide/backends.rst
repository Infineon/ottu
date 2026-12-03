Backends
========

A backend defines how a test is built and programmed. ottu ships two backends,
and you can write your own for any toolchain that has a command line. See
:ref:`concepts-backend` for the idea.

Choosing a backend
------------------

The ``backend`` key of ``.ottu`` accepts either:

- the name of a built-in backend, ``arduino-cli`` or ``debug``; or
- the path to a backend file, relative to the project root or absolute.

If the value is the path of an existing file it is loaded as a backend file;
otherwise it must be a built-in name.

.. code-block:: yaml

   # .ottu
   version: 1
   backend: backends/my-toolchain.yaml

Built-in backends
-----------------

ottu ships two built-in backends.

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      Compiles with ``arduino-cli compile -b {name} --verbose`` and uploads with
      ``arduino-cli upload ... -b {name} --port {address}``. The ``name`` of the
      device must be the fully qualified board name (FQBN), for example
      ``arduino:avr:uno``. The build definitions are given to the compiler
      through the ``compiler.cpp.extra_flags`` build property. The build is
      verbose because a plain ``arduino-cli compile`` prints nothing until it
      ends, and the backend sets an ``idle_timeout`` of 20 seconds that stops
      a command which prints nothing for that long.

``debug``
   Runs ``echo`` instead of a real toolchain. It helps to see which commands
   would run, but the run itself still needs a connected device.

Writing a backend file
----------------------

A backend file is a YAML mapping with a ``build`` command, a ``program``
command, or both:

.. code-block:: yaml

   build: make -C {test_path} BOARD={name} CFLAGS="{defines}"
   program: flash-tool --port {address} --image {test_path}/build/firmware.bin
   define_prefix: "-D"
   program_attempts: 3
   idle_timeout: 120

``build``
   The command that builds the test.

``program``
   The command that flashes the device.

``define_prefix``
   Text written in front of every build definition. It defaults to ``-D``.
   Set it to something else, or to an empty string, for toolchains that take
   definitions another way.

``program_attempts``
   How many times a failing ``program`` command is attempted. It defaults
   to ``3``, pausing one second between attempts. The ``build`` command is
   never retried.

``idle_timeout``
   How many seconds a command may print nothing before it is killed and its
   step is reported as a timeout. Any output restarts the wait, so a slow
   build that keeps printing is never stopped, and a hung one is stopped soon
   after it falls silent. Choose it longer than the longest silent stretch of
   your toolchain. It is off by default, so a command may stay silent for as
   long as it needs. A timed out ``program`` command is retried like a
   failing one.

At least one of ``build`` and ``program`` is required, and any other key is
ignored.

Commands
~~~~~~~~

A command is written either as a string, which is split into arguments like a
shell would, or as a list of arguments:

.. code-block:: yaml

   build:
     - make
     - -C
     - "{test_path}"

Commands are run directly, not by a shell, so pipes, redirections and variable
expansion are not available. To use them, call a shell explicitly, as in
``sh -c '...'``. The output of a command is captured. A command that fails does
not stop ottu: the steps after it are not run, so a failed build is not
flashed, and its output is not shown.

Commands run in the directory where ottu was started.

Placeholders
~~~~~~~~~~~~

Placeholders in braces are replaced in every argument:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Placeholder
     - Value
   * - ``{test_path}``
     - Absolute path of the test file.
   * - ``{name}``
     - Name of the device.
   * - ``{device}``
     - Same as ``{name}``.
   * - ``{address}``
     - Serial port of the device.
   * - ``{defines}``
     - The build definitions, each preceded by ``define_prefix``. Used in the
       ``build`` command only; in ``program`` it expands to nothing.

An argument that is exactly ``{defines}`` expands to one argument per
definition. Inside a longer argument, the definitions are joined with spaces,
such as ``CFLAGS="{defines}"`` above.

Only the placeholders in the table exist. Any other braces, even in a literal
text, make the command fail, so a literal brace has to be doubled (``{{`` and
``}}``). A command that uses ``{name}`` needs a device that has a name.

The definitions that ottu passes are described in :doc:`writing-tests`. A
build command without ``{defines}`` ignores them.
