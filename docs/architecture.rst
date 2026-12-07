Architecture
============

This page describes how ottu is organized internally. It is meant for
contributors and for people who embed ottu or extend it (see
:doc:`custom-integration`). It describes the code as it is today.

Overview
--------

The ``ottu`` package is made of small modules with one responsibility each:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Module
     - Responsibility
   * - :gh_main:`ottu/cli`
     - The command line, built with ``click``. Parses option values, wires the
       other modules together and renders the console report.
   * - :gh_main:`ottu/config.py`
     - The project file (``.ottu``) model.
   * - :gh_main:`ottu/device`
     - Devices: the device list, device selectors, queries, and the access
       (transport) to the hardware.
   * - :gh_main:`ottu/backend`
     - Build and flash commands, defined declaratively in YAML.
   * - :gh_main:`ottu/device_output`
     - Reading the output of a device under test and interpreting it into a
       result.
   * - :gh_main:`ottu/test`
     - One test: test selectors (``path.py``), the sequence connect, build,
       flash, execute (``test.py``), its progress reports and observers
       (``report.py``), and the exporter of result files (``export.py``).
   * - :gh_main:`ottu/suite`
     - Suites: validation and resolution of inputs (builder), the modes in
       which tests run on devices (runners), and the suite reports and
       observers (``report.py``).
   * - :gh_main:`ottu/plan.py`
     - Test plans: the file model, selection of suites, and combination of
       devices with command-line options.

Dependencies go downwards: ``cli`` uses ``plan`` and ``suite``, which use
``test``, which uses ``backend``, ``device`` and ``device_output``. There is no
general reporter: each module defines and publishes its own reports, and the
modules above it aggregate them. The ``backend``, ``suite`` and ``cli``
packages re-export nothing from their ``__init__``: import ``Backend`` from
``ottu.backend.backend``, the command results from ``ottu.backend.result`` and
``SuiteBuilder`` from ``ottu.suite.builder``. This lets the test reports use the
backend results without loading the backend runner, and keeps the imports free
of cycles. ``ottu.test`` also leaves ``Test`` out of its ``__init__``. Nothing
in the core depends on ``cli``. ``backend``, ``device`` and ``device_output`` are
independent of each other and of everything above them, and may only share
``config``; the ``import-linter`` contracts in ``pyproject.toml`` enforce this
in CI.

Life of an ``ottu run``
-----------------------

#. **Context.** The ``cli`` group finds the project root (the nearest ``.ottu``
   upwards) and keeps it, with the working directory, in a ``CliContext``.
#. **Loading.** ``run`` loads the project configuration into a
   ``TestPathContext`` and the backend into a ``Backend``, and creates the
   observers: ``CliOutput`` for the console and ``TestOutputExporter`` for the
   result files.
#. **Inputs.** The strings of the command line become typed values:
   ``TestPathInput``, ``SuiteCount``, ``SuiteDeviceInput`` and, put together, a
   ``SuiteInput``. With ``--plan``, ``Plan`` builds a ``SuiteInput`` for each
   suite of the file instead.
#. **Building.** ``SuiteBuilder.build`` validates the input for its mode, resolves
   the test files, loads the device list and resolves the candidate devices into
   a *device pool*. It returns a ``Suite`` of the class that fits the inputs.
#. **Running.** ``Suite.run`` books the connected devices of the pool, acquires
   them, announces the suite to the observers, and calls the mode-specific runner.
#. **Testing.** For each test, ``Test.run`` connects to the device, runs the
   backend (build, then flash), and, while the test executes, parses the output
   into a result. Every status change is published as a ``TestReport``.
#. **Reporting.** The observers react to the reports: the console updates a
   line, and the exporter writes the output of finished tests to a file.

Design points
-------------

Typed inputs, validated early
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Everything that comes from a user is turned into a ``pydantic`` model or an
immutable dataclass as soon as possible: the project file, the device list, the
plan, and the parsed command-line values. Invalid input is rejected before any
hardware is touched.

Suites: build, then run
~~~~~~~~~~~~~~~~~~~~~~~

Suites are split in two phases. The **builder** (:gh_main:`ottu/suite/builder.py`)
answers "what is asked for?": it validates the inputs, resolves test files and
candidate devices. Which rules apply depends on whether any test has a role, and
the builder picks a validator and a device resolver accordingly. It does not
check that devices are plugged in.

The **runner** (:gh_main:`ottu/suite/suite.py`) answers "how is it run?". ``Suite``
defines the shared lifecycle in ``run()``, and each execution mode is a subclass
that implements two steps:

- ``_book_devices()`` chooses, among the pool, the connected devices the suite
  needs;
- ``_runner(devices)`` assigns them to the tests and runs them.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Class
     - Chosen when and how it runs
   * - ``SuiteRole``
     - Some test has a role. All tests run concurrently, one group of devices per
       role.
   * - ``SuiteDistributed``
     - There is more than one job. The tests are split into slices, each run by
       its own process on its own devices, as a sequential or replicated suite.
   * - ``SuiteReplicated``
     - The count is above one. Each test runs on that many devices at the same
       time, tests one after the other.
   * - ``SuiteSequential``
     - Otherwise. Tests run one after another on one device.

The choice is made by ``SuiteBuilder._suite_class``, in the order of the table.
Adding a mode means adding a subclass, and a rule in that method; the lifecycle
and the other modes are untouched.

Devices and transports
~~~~~~~~~~~~~~~~~~~~~~

A ``Device`` holds a name, features, and an optional ``DeviceAccess``. The access
is an abstract class that knows how to recognize a value that belongs to its
transport (``from_value``), resolve and validate the hardware (``acquire``), tell
whether it is present (``is_connected``) and open a connection (``connect``). The
only implementation is ``DeviceAccessSerial``, built on ``pyserial``. Everything
else treats connections through the small ``DeviceConnection`` protocol
(``readline`` and ``close``).

Selecting devices is separate from accessing them: ``DeviceQuery`` filters a list
of devices with ``DeviceInput`` values, with the same rules for ``--device``,
``requires.device`` in plans and ``ottu device query``.

Backends as data
~~~~~~~~~~~~~~~~

A ``Backend`` is an immutable value loaded from YAML: command templates and a
couple of settings. There is no backend class hierarchy to extend. To support a
toolchain, you describe its commands (see :doc:`/user-guide/backends`).

Interpreting output
~~~~~~~~~~~~~~~~~~~

``DeviceOutputParser`` reads lines from a ``DeviceOutputConnection`` (satisfied
by a ``DeviceConnection``, without importing it) until the frame
ends or the device goes idle. ``DeviceOutputFrame`` is a small state machine
that recognizes the begin and end markers. Subclasses decide the result from
the captured lines: ``DeviceOutputParserExpected`` compares them with the
``.exp`` file and ``DeviceOutputParserUnity`` reads the Unity summary.
``DeviceOutputParserFactory.create`` selects the parser for a test.

Concurrency and reporting
~~~~~~~~~~~~~~~~~~~~~~~~~

Tests that run at the same time (replicas, roles, jobs) run in separate
processes created with ``multiprocessing``. A child process cannot update the
console of the parent, so it publishes its reports on a queue
(``QueueTestReportObserver``), and the parent drains it and forwards the reports
to the real observers (``QueueTestReportRelay``). This keeps observers simple
and single-threaded.

Observers are plain objects. A ``TestReportObserver`` has ``report_changed``.
An observer that also defines ``suite_started`` or ``suite_skipped`` is notified
of those events as well; the notifiers detect these methods at run time.

Test plans
~~~~~~~~~~

A ``Plan`` creates one suite per selected plan suite, using ``SuiteBuilder``.
Before it does, it combines the devices the suite requires with the devices
asked for in the command line: pairs of the same role are merged, and conflicting
pairs are dropped. A suite left without any pair, or for which the builder
reports ``InsufficientDevicesError``, is skipped.
