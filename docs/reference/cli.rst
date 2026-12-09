Command-line
============

.. code-block:: text

   ottu [--working-dir PATH] [--version] [--help] COMMAND [ARGS]...

Global options
--------------

``--working-dir PATH``
   Use ``PATH`` instead of the current directory as the working directory. The
   project root is looked for from there, and relative tests are resolved from
   there.

``--version``
   Print the version and exit.

``--help``
   Show the help and exit. It is available for every command.

Commands
--------

``run``
   Run tests on devices.

``device``
   Inspect devices. Its only subcommand is ``query``.

``ottu run``
------------

.. code-block:: text

   ottu run [OPTIONS] [TESTS]...

Builds, flashes and runs tests, and reports the results. See
:doc:`/user-guide/running-tests` for a guided tour.

``TESTS``
   Zero or more tests to run, each a *test selector* (see
   :ref:`ref-cli-syntax`). Without any, the tests are discovered in the test
   directories of the project. With ``--plan``, the arguments are suite names
   or glob patterns of suite names instead.

``--exclude TEXT``, ``-x TEXT``
   A test to leave out, as a test selector; it can be repeated. With
   ``--plan``, a suite name or glob pattern of suite names. Not supported for
   role tests.

``--device TEXT``
   A device that tests may run on, as a *device selector*. It can be repeated,
   and each repetition is an alternative. Without it, any device of the list may
   be used. Only devices that are connected are used, in the order of the device
   list. With the form ``role=ROLE,...`` it is assigned to a role. With
   ``--plan``, it is combined with the devices every suite requires; suites it
   conflicts with, or that have too few matching devices in ``--dev-list``, are
   skipped, unless the suite was named exactly, which is an error.

``--dev-list PATH``
   The device list (see :doc:`device-list`) that ``--device`` values are
   resolved against. Without it, ``--device`` must fully identify the device.

``--count COUNT``, ``-c COUNT``
   How many times each test is repeated, on that many distinct devices, as a
   *count*. For role tests, a count per role. With ``--plan``, it replaces the
   counts of the plan. If the device list cannot serve it although it could serve
   the suite without it, that is an error, not a skip.

``--jobs INTEGER``, ``-j INTEGER``
   The maximum number of concurrent jobs, at least 1. The default is 1. With
   ``--plan``, it applies to each suite, and is an error, not a skip, when the
   device list cannot serve it although it could serve the suite without it. Not
   supported for role tests.

``--retries INTEGER``
   The number of additional whole-test attempts after a ``FAIL`` or ``ERROR``.
   The default is 0. Retries apply to each test execution independently, except
   in role-based suites, where all roles are rerun together if any role fails or
   errors. ``UNVERIFIED`` results are not retried. Backend command retries are
   separate and remain controlled by the backend definition.

``--plan FILE``, ``-P FILE``
   A test plan (see :doc:`test-plan`) whose suites are run. The file must exist.

The suite is run in the mode these options select: sequential by default,
replicated with ``--count``, distributed with ``--jobs`` and role-based when
tests have roles (see :ref:`concepts-suite`).

In a role-based suite, every test argument has a role, and each role names a
single test file. Every role runs on its own device, never shared with another
role, and all the roles start together. A suite cannot mix tests with and
without role.

``ottu device query``
---------------------

.. code-block:: text

   ottu device query [OPTIONS] KEY

Prints the value of ``KEY`` for each device of a device list that matches the
filters, one per line. ``KEY`` is ``name``, ``uid``, ``address`` or
``features``. Features are printed as JSON. Devices that have no value for the
key are not printed.

``--dev-list PATH``
   The device list. Required. Relative to ``--working-dir``.

``--filter TEXT``, ``-f TEXT``
   A device selector (without ``role``) that devices must match; it can be
   repeated, and a device matching any of them is printed. Without filters, all
   devices match.

``--only-connected`` / ``--all``
   Consider only the connected devices (the default), or all those of the list.

.. _ref-cli-syntax:

Value syntax
------------

Test selector
~~~~~~~~~~~~~

``SELECTOR`` or ``ROLE=SELECTOR``.

A selector is a file, a directory, or a glob pattern, relative or absolute. The
form with ``ROLE`` assigns the test to a role. Because ``=`` separates the role,
a selector containing ``=`` cannot be used.

Device selector
~~~~~~~~~~~~~~~

``IDENTIFIER`` or ``KEY=VALUE[,KEY=VALUE...]``.

An identifier is a serial port, a hexadecimal UID or a name, in that order of
recognition. In the second form, all the pairs must hold for the same device,
and the keys are:

.. list-table::
   :widths: 20 80

   * - ``name``
     - Name of the device.
   * - ``uid``
     - UID of the device (hexadecimal).
   * - ``address``
     - Serial port: ``/dev/ttyACM*``, ``/dev/ttyUSB*`` or ``COM*``.
   * - ``features``
     - A feature, or a JSON list of features that must all be present.
   * - ``role``
     - The role the device is for. Only for ``ottu run``.

Values that start with ``[`` or ``{`` are read as JSON, and commas inside them
do not separate pairs. A key can be given only once, and no value can be empty.

Count
~~~~~

A positive integer, or ``ROLE=COUNT[,ROLE=COUNT...]`` for role tests.

Retries
~~~~~~~

A non-negative integer. The number is additional attempts: ``--retries 2``
allows up to three complete executions of a test. Each attempt reconnects to
the device and reruns the backend sequence before observing test output.

Exit status
-----------

``0``
   The command succeeded. For ``ottu run``: every test passed or is
   ``UNVERIFIED``; suites skipped by a plan do not count.

``1``
   ``ottu run``: at least one test ``FAIL``\ ed. This takes precedence over ``2``.

``2``
   ottu could not do what was asked: the command line, a file or a device is
   invalid or missing, no test was found, a plan suite could not start, or a test
   is ``ERROR`` (for example a failed build or flash command, or a device lost
   while the test ran). It is also the status of a usage error of any command.

``70``
   A bug in ottu: an unexpected exception that nothing handled. The traceback and
   the line ``ottu: internal error: ...`` are printed to the standard error.
   Without this status, Python would exit with ``1``, which is the status of a
   failed test. Please report it.

See :doc:`/user-guide/automation` for how a CI job can use them.

Environment
-----------

ottu does not read any environment variable of its own.
