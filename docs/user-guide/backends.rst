Backends
========

A backend defines an ordered sequence of commands that prepares a device for
testing. ottu ships two backends, and you can write your own for any toolchain
that has a command line. See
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
      ends, and its commands set an ``idle_timeout`` of 20 seconds that stops
      a command which prints nothing for that long.

``debug``
   Runs ``echo`` instead of a real toolchain. It helps to see which commands
   would run, but the run itself still needs a connected device.

Writing a backend file
----------------------

A backend file is a YAML mapping of named commands. Every key except
``define_prefix`` and ``idle_timeout`` names a command, and commands run in the
order they appear:

.. code-block:: yaml

   compile:
     command: make -C {test_path} BOARD={name} CFLAGS="{defines}"
     status: Compiling test
     retries: 1
   prepare-device:
     command: flash-tool --port {address} --image {test_path}/build/firmware.bin
     status: Preparing device
     retries: 3
   define_prefix: "-D"
   idle_timeout: 120

Each command has a required ``command`` (string or argument list), an optional
``status`` (the status of the test while the command runs, shown in the terminal
and in its report), a ``retries`` attempt count (default ``1``), an
optional per-command ``idle_timeout``, and optional ``extra_args`` appended
to its command. A failed command stops the sequence. Retries are handled by
the command itself, with a one-second pause between attempts.

``define_prefix``
   Text written in front of every build definition. It defaults to ``-D``.
   Set it to something else, or to an empty string, for toolchains that take
   definitions another way.

``idle_timeout``
   How many seconds a command may print nothing before it is killed and its
   step is reported as a timeout. Any output restarts the wait, so a slow
   build that keeps printing is never stopped, and a hung one is stopped soon
   after it falls silent. Choose it longer than the longest silent stretch of
   your toolchain. It is off by default, so a command may stay silent for as
   long as it needs. A timed out command is retried like a failing one.

Commands
~~~~~~~~

The ``command`` of a step is written either as a string, which is split into
arguments like a shell would, or as a list of arguments:

.. code-block:: yaml

   compile:
     command:
       - make
       - -C
       - "{test_path}"

Commands are run directly, not by a shell, so pipes, redirections and variable
expansion are not available. To use them, call a shell explicitly, as in
``sh -c '...'``. The output of a command is captured. A failed command stops
the sequence after exhausting its retries, except when its tool does not exist,
which fails at once.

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
     - The build definitions, each preceded by ``define_prefix``.

An argument that is exactly ``{defines}`` expands to one argument per
definition. Inside a longer argument, the definitions are joined with spaces,
such as ``CFLAGS="{defines}"`` above.

Only the placeholders in the table exist. Any other braces, even in a literal
text, make the command fail, so a literal brace has to be doubled (``{{`` and
``}}``). A command that uses ``{name}`` needs a device that has a name.

The definitions that ottu passes are described in :doc:`writing-tests`. A
command without ``{defines}`` ignores them.
