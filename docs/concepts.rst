Basic concepts
==============

This page defines the terms used throughout the documentation and shows how they
relate to each other and work together to produce test results. Each concept
links to the user guide and reference pages where you meet it in practice.

.. contents::
   :local:
   :depth: 1

Overview
--------

The concepts below relate to each other as follows:

- A :ref:`project <concepts-project>` holds your tests and a ``.ottu`` file. The
  file selects the :ref:`backend <concepts-backend>` and tells ottu where the
  :ref:`tests <concepts-test>` are.
- A :ref:`test plan <concepts-plan>` is a collection of
  :ref:`suites <concepts-suite>`. A suite is a collection of tests, with the
  devices it requires. Without a plan, the options of ``ottu run`` define a
  single suite.
- The device list is a catalog of the :ref:`devices <concepts-device>` ottu may
  use. ottu matches what each suite requires, and the ``--device`` option, against
  it, and uses the connected devices.

.. image:: img/ottu-concepts-relationship.png
   :alt: Relationships between the ottu concepts
   :align: center
   :width: 100%
   :class: image-spaced

To produce the results, ``ottu run`` goes through these steps:

#. It loads the project configuration, and the test plan if there is one, and
   builds the suites with their tests.
#. It picks, from the device list, the connected devices that match what each
   suite requires. A suite of a plan without enough matching devices is skipped.
#. For each test, it connects to the device, then the
   :ref:`backend <concepts-backend>` builds the test and programs the device.
#. It reads the output the device prints on its serial port, until the end
   marker arrives or the device stays silent.
#. It derives the :ref:`result <concepts-output>` from the output: ``PASS``,
   ``FAIL`` or ``UNVERIFIED``.
#. It reports the results in the terminal, with a summary for each suite, and
   saves the output of each test in a file.

.. image:: img/ottu-asset-produce-results.png
   :alt: Steps to produce test results and input and asset consumption
   :align: center
   :width: 100%
   :class: image-spaced

.. _concepts-project:

Project
-------

A **project** is a directory tree that holds your tests and whose root contains
a ``.ottu`` file. This is the *project configuration* file, written in YAML. It
selects the backend and tells ottu where the tests are. Its keys are listed in
:doc:`/reference/project-file`, and :doc:`/user-guide/project-setup` shows how to
organize a project.

When you run ottu, it looks for ``.ottu`` in the current directory and then in
each parent directory. The first directory that contains one is the **project
root**. Use the global ``--working-dir`` option to start from another directory.
Without a ``.ottu`` file, ottu uses defaults with the ``debug`` backend.

The following is a minimal ``.ottu`` file:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         version: 1
         backend: arduino-cli
         test_dirs:
           - tests
         test_include_patterns:
           - "**/*.ino"
         test_exclude_patterns:
           - "**/*.exp"

.. _concepts-test:

Test
----

A **test** is a single file that ottu builds, flashes onto a device and runs
there. Which files are tests, and how to choose them, is up to the project
configuration and the command line:

- With no test argument, ottu *discovers* tests: it searches the test
  directories (recursively) for files matching ``test_include_patterns``, and
  leaves out files matching ``test_exclude_patterns``.
- A test argument can be a **file**, a **directory** (the files directly inside
  it), or a **glob pattern**. Relative arguments are looked up in the working
  directory, then in the project root, then inside each test directory of
  both. Absolute paths are used as they are.
- Files matching ``test_exclude_patterns`` are removed from any selection, so a
  directory that also holds support files, such as expected-output files,
  needs an exclude pattern for them.

While a test executes it goes through the statuses ``connecting``, the status of
each backend command (by default ``building`` and ``programming``),
``executing`` and ``done``, shown live in the terminal. They are
described in :doc:`/reference/output`.

.. _concepts-device:

Device (DUT)
------------

A **device** is a board that tests run on, also known as the *device under
test* (DUT). A device is identified by up to three values:

``name``
   What the backend needs to build for the board. Its format depends on the
   backend.

   .. tab-set::
      :sync-group: backend

      .. tab-item:: arduino-cli
         :sync: arduino-cli

         The fully qualified board name, such as ``arduino:avr:uno``.

``uid``
   The unique serial number of the board's USB serial interface. It survives
   reconnection, even when the port name changes.

``address``
   The serial port, such as ``/dev/ttyACM0`` or ``COM3``.

A device can also carry **features**: free labels that describe its
capabilities, such as ``gpio``. Features let a suite ask for "a board with
``gpio``" instead of naming a board.

The **device list** is a YAML file that describes the boards you own, given to
ottu with ``--dev-list``. Its format is in :doc:`/reference/device-list`.

Selecting devices
~~~~~~~~~~~~~~~~~

The ``--device`` option describes the devices you want. All the values of one
``--device`` must match the same device. Repeating the option gives
*alternatives*: a device matching any of them is acceptable. With no
``--device`` at all, any device of the list is acceptable. The syntax is in
:doc:`/reference/cli`, and :doc:`/user-guide/devices` shows examples.

Only devices that are **connected** at run time are used, in the order of the
device list. A device is connected when a serial port with the right address
and UID is present.

.. _concepts-backend:

Backend
-------

A **backend** knows how to build a test and program it onto a device. It is a
set of command templates that ottu runs for every test:

``build``
   Builds the test. It runs once per whole-test attempt.

``program``
   Flashes the device. It is retried, up to three attempts by default, because
   programming can fail for transient reasons such as a dropped USB transfer.

The backend retries each command independently. The ``--retries`` option of
``ottu run`` is a separate whole-test retry: after a test returns ``FAIL`` or
``ERROR``, it reconnects and runs the complete backend sequence again. This
means a build is repeated when a whole-test retry is requested.

The commands may use placeholders, such as the test path and the name of the
device, which ottu fills in per test and device. They are listed in
:doc:`/reference/backend-file`.

ottu ships two backends, selected by name in ``.ottu``:

``arduino-cli``
   Builds with ``arduino-cli compile`` and flashes with ``arduino-cli upload``.

``debug``
   Prints the commands instead of running a toolchain. Use it to try ottu
   without a build system.

To use another toolchain, set ``backend`` to the path of your own YAML file,
relative to the project root. See :doc:`/user-guide/backends`.

.. _concepts-output:

Test output and result
----------------------

While a test executes, ottu reads the lines the device prints on its serial port
and turns them into a **result**: ``PASS`` when the output shows that the test
succeeded, ``FAIL`` when it shows a failure or the test did not finish properly,
and ``UNVERIFIED`` when there is nothing to judge the output against. When ottu
cannot run or observe the test at all, because a backend command failed or the
device cannot be opened, the result is ``ERROR``.

The result is derived from the output in one of two ways: it is compared with
an **expected output** file, or a **Unity** summary line is read. The rules are
in :doc:`/reference/output`, and :doc:`/user-guide/writing-tests` explains how to
write tests ottu understands.

Framing
~~~~~~~

A device may print other text besides the test output, such as boot messages.
To tell them apart, the test can enclose its output between two **markers**:

.. code-block:: text

   === ottu begin <token> ===
   ...test output...
   === ottu end <token> ===

Only what is between the markers is kept, and ottu stops reading when the end
marker arrives. The ``<token>`` is generated for each run and handed to the
build through the ``{defines}`` placeholder of the backend. The test prints it
back, which proves the firmware on the device is the one that was just built.
The :doc:`target libraries <user-guide/target-libraries>` print the markers for
you.

ottu also stops reading when the device has been silent for 60 seconds, so
output without markers is only judged after that wait. See
:doc:`/reference/output` for the details.

.. _concepts-suite:

Suite
-----

A **suite** is a set of tests executed together on a set of devices, and the
unit that ottu reports on. Each ``ottu run`` command builds one suite, or one per
suite of a test plan.

The options given to ``ottu run`` select the **execution mode** of the suite,
that is, how its tests are assigned to devices:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * - Mode
     - Selected when
     - Behavior
   * - Sequential
     - The default.
     - The tests run one after another on a single device.
   * - Replicated
     - ``--count N`` is greater than 1.
     - Each test runs ``N`` times, on ``N`` distinct devices at the same time.
       The tests follow one another.
   * - Distributed
     - ``--jobs J`` is greater than 1.
     - The tests are split across up to ``J`` parallel jobs. Each job has its
       own devices, and runs its tests sequentially (or replicated, with
       ``--count``).
   * - Role
     - Tests are qualified with a role.
     - Tests that cooperate run at the same time on different devices.

The options are described in :doc:`/reference/cli`, and
:doc:`/user-guide/running-tests` shows how to use them.

Roles
~~~~~

A **role** names the part a test plays in a multi-device scenario, such as
``server`` and ``client``. A role is attached to a test with ``role=test``.
Every role runs on its own device, never shared with another role, and all roles
start together. Each role names exactly one test file, and ``--count`` can set
the number of devices of each role. See :doc:`/user-guide/running-tests` for an
example and the rules for roles.

.. _concepts-plan:

Test plan
---------

A **test plan** is a YAML file that defines several named suites, run with
``ottu run --plan``. Each suite lists its tests and the devices it requires. A
suite whose requirements no available device satisfies is **skipped**
(``SKIP``) instead of failing the run. This lets one plan serve benches that own
different boards. A suite whose boards are listed but not connected is not
skipped: it is reported as ``ERROR`` and the command exits with status ``2``. The format is in :doc:`/reference/test-plan`, and
:doc:`/user-guide/test-plans` shows how plans are used.

When a plan is used, the test arguments of ``ottu run`` select suites by name
(glob patterns allowed), and ``--exclude`` leaves some out.

Results and reports
-------------------

Results are reported in two places: **the terminal**, with one line per test and
a summary for each suite, and **output files**, where the output of every
finished test is saved under a ``results`` directory. See
:doc:`/reference/output` for both.

.. note::

   ``ottu run`` exits with ``0`` when every test passed (or is ``UNVERIFIED``),
   ``1`` when a test failed, and ``2`` when ottu could not run the tests properly.
   See :doc:`/user-guide/automation`.
