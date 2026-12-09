Custom integration
==================

ottu is meant to fit your toolchain, your hardware and your automation. This
page lists what you can customize today, and how.

.. list-table::
   :header-rows: 1
   :widths: 30 25 45

   * - You want to...
     - Mechanism
     - Where
   * - Use another build or flash tool
     - Backend file (YAML)
     - :ref:`custom-backend`
   * - Make a target report its result
     - Output conventions
     - :ref:`custom-target`
   * - Drive ottu from Python and consume its events
     - Python API and observers
     - :ref:`custom-python`
   * - Reach devices through another transport
     - ``DeviceAccess`` subclass
     - :ref:`custom-transport`

.. warning::

   ottu is in alpha, and the Python API described below is internal: it may change
   without notice. The command line and the YAML files are the interfaces meant
   for users.

.. _custom-backend:

Another toolchain: a custom backend
-----------------------------------

A backend is a YAML file with the commands that build and program a device. No
Python code is needed. Create the file, and point ``.ottu`` at it:

.. code-block:: yaml

   # backends/zephyr.yaml
   build: west build -b {name} {test_path} --pristine -- {defines}
   program: west flash

.. code-block:: yaml

   # .ottu
   version: 1
   backend: backends/zephyr.yaml

The commands can use the device, the test and the build definitions through
placeholders. The full format is in :doc:`/reference/backend-file`, and the
guide is :doc:`/user-guide/backends`. Remember that ottu needs the device to
print its output on a serial port, and that the ``{defines}`` placeholder is how
the framing definitions reach your build.

.. _custom-target:

Another target framework: the output conventions
------------------------------------------------

Whatever the framework or language on the device, ottu only sees the lines it
prints on the serial port. The ``ottu-target`` and ``arduino-ottu-target``
libraries implement the conventions below for C and for Arduino (see
:doc:`user-guide/target-libraries`), and are the reference for porting them to
another platform. A target integrates with ottu by following one of these
conventions (see :doc:`/user-guide/writing-tests`):

- print a Unity summary line (``N Tests M Failures K Ignored``); or
- print output that matches an expected-output file; and, optionally,
- enclose the output in the ``=== ottu begin <token> ===`` and
  ``=== ottu end <token> ===`` markers, with the token that the build received in
  ``OTTU_TEST_FRAME_TOKEN``.

Support for another test framework therefore consists of a small piece of target
code that prints the framework's results in one of these ways.

.. _custom-python:

Driving ottu from Python
------------------------

The command line is a thin layer over the ``ottu`` package. To integrate ottu into
a larger tool, such as a lab dashboard, you can build and run a suite directly and
receive its events with an observer:

.. code-block:: python

   from pathlib import Path

   from ottu.backend.backend import Backend
   from ottu.suite.builder import SuiteBuilder, SuiteInput
   from ottu.test import TestPathContext, TestPathInput, TestReport


   class Collector:
       """Receives an event for every status change of every test."""

       def __init__(self) -> None:
           self.reports: list[TestReport] = []

       def report_changed(self, report: TestReport) -> None:
           self.reports.append(report)

       # Optional: observers that define these are also told about suites.
       def suite_started(self, report) -> None:
           print("suite", report.name, "on", [d.name for d in report.devices])


   root = Path.cwd()
   context = TestPathContext.load(working_dir=root, project_root=root)
   collector = Collector()

   suite = SuiteBuilder.build(
       context,
       SuiteInput(test_inputs=(TestPathInput(test_selector="hello-universe"),)),
       Path("devices.yaml"),
       backend=Backend.load(project_root=root),
       observers=(collector,),
       name="nightly",
   )
   suite.run()

   for report in collector.reports:
       if report.finished:
           print(report.test_path.file_name, report.result)

``SuiteBuilder.build`` validates the input and returns a suite of the mode that
fits; ``suite.run()`` runs it and returns the final reports. Before it books any
device, ``suite.run()`` calls ``Test.validate()`` on every test and raises
``OttuInputError`` for output options that cannot work, such as the ``exp-match``
parser without an expected-output file, or custom framing markers that are not
plain text (they are passed to the build as definitions). Pass
``count_input``, ``device_inputs``, ``exclude_test_inputs`` and ``jobs`` to
select the other modes, like the command-line options do. A ``TestReport`` holds
the test path, the free-text status, the device, and a ``TestOutput`` with its result.
``report.finished`` is true on the final report, once its output has a result.
When a backend command stopped the test, ``report.output.failed_command`` names
it, for example ``flash``, and the result is ``ERROR``; it is ``None`` when the
result comes from the output of the device, or from an error such as a device
that could not be opened (``report.output.source`` is then a ``TestErrorOutput``
with the ``message``).

Observers receive the reports in the parent process, also for tests that run in
parallel. An observer that raises does not stop the run: the failure is shown
as a ``Warning: ... failed and was ignored`` line (a Python ``OttuWarning``) and
the other observers still receive the report. The ``TestOutputExporter`` and
``CliOutput`` of the command line are
observers of this kind, and a good reference (:gh_main:`ottu/test/report.py`,
:gh_main:`ottu/cli/output.py`).

.. _custom-transport:

Another transport: a ``DeviceAccess`` subclass
----------------------------------------------

Devices are reached through a ``DeviceAccess`` object. The serial implementation
is ``DeviceAccessSerial`` (:gh_main:`ottu/device/serial.py`). A new transport
subclasses ``ottu.device.DeviceAccess`` and implements:

``_from_value(value)`` (class method)
   Return an access object when a bare identifier or address belongs to this
   transport, and ``None`` otherwise. Be strict, as every transport is asked in
   turn.

``_validate()``
   Check the address and UID of the object, raising
   ``ottu.errors.OttuInputError`` if invalid so that the command line reports it
   without a traceback.

``acquire()``
   Resolve the hardware, for example find the address from the UID, and return
   the resolved access.

``is_connected()``
   Whether the hardware is present now.

``connect(config)``
   Open a connection and return an object with ``readline() -> bytes`` and
   ``close()``.

A subclass is picked up as soon as it is defined, because the accesses are found
through ``DeviceAccess.__subclasses__()``; the module that defines it must be
imported before devices are resolved.

At this time ottu has no plugin mechanism, so the ``ottu`` command cannot load
such a class. A new transport must therefore be part of the ottu package, or be
used from your own Python program (see above). The connection is opened with an
empty configuration, so any settings, such as the baud rate of a serial port,
use the defaults of the transport.
