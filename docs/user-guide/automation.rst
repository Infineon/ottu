Using ottu in CI and labs
=========================

ottu runs without interaction, so it can drive a bench of boards from a CI job or
a scheduled task. This page collects what to know when you do so.

Run on the machine the boards are attached to
---------------------------------------------

ottu reads the boards through local serial ports, so it must run on the machine
they are plugged into. In a CI system, this means a runner (for example a
self-hosted one) on that machine, with permission to open the serial ports
(see :doc:`/installation`).

One plan for several benches
----------------------------

Keep one device list per bench, describing the boards attached to it, and one
shared test plan. Suites whose required devices are missing from a bench's list
are skipped instead of failing (see :doc:`test-plans`):

.. code-block:: bash

   ottu run --plan plan.yaml --dev-list benches/bench-a.yaml

Running selected suites, such as a quick smoke run, is a matter of selecting by
name:

.. code-block:: bash

   ottu run --plan plan.yaml --dev-list benches/bench-a.yaml 'smoke-*'

Collect the results
-------------------

The output of every finished test is saved in a ``results`` directory inside the
test directory (see :doc:`project-setup`). Publish that directory as a job
artifact, together with the console output, to keep the history of what the
devices printed.

Decide pass or fail
-------------------

The exit status of ``ottu run`` tells a CI job what happened:

``0``
   Every test passed or is ``UNVERIFIED``. Suites skipped by a plan do not fail
   a run.

``1``
   At least one test ``FAIL``\ ed. This wins over ``2``, so that a real failure is
   never hidden behind a problem of the bench.

``2``
   ottu could not run the tests properly: the command line, a file or a device is
   invalid, a board is not connected, a test is ``ERROR`` (for example because its
   build or flash command failed or the device was lost), or a plan suite could
   not start.

``70``
   A bug in ottu. It has its own status so that a crash is never mistaken for a
   failing test; the traceback is printed to the standard error.

A job that only needs to know whether to go on can stop at the status. To react to
the cause, a script can tell a failing test from a problem of the bench:

.. code-block:: bash

   ottu run --plan plan.yaml --dev-list bench.yaml | tee ottu.log
   status=${PIPESTATUS[0]}
   case $status in
     0) echo "all tests passed" ;;
     1) echo "tests failed: see the failure details"; exit 1 ;;
     70) echo "bug in ottu: report it with the traceback"; exit 70 ;;
     *) echo "the bench or the setup needs attention"; exit "$status" ;;
   esac

.. note::

   ``UNVERIFIED`` gives ``0``, because ottu had nothing to judge the output by, as
   for a plain smoke test. It is shown in the summary. To have such tests fail the
   job, give the test an expected-output file or a Unity summary, which makes
   it ``PASS`` or ``FAIL``.

A finished suite ends with a summary such as ``> summary : only 2 out of 3 tests
passed``, and a plan ends with a ``> plan summary :`` report that lists the
suites by outcome, including the skipped ones. A test whose build or flash command
failed ends with ``ERROR`` and the name of the command, for example
``ERROR (flash)``, and does not stop the other tests. An error found before any
test runs, such as an invalid file or a device that is missing without a plan,
stops the command at once. In a plan, a suite whose listed devices are not
connected is reported as ``ERROR`` and the other suites still run.

Scripting with the device list
------------------------------

``ottu device query`` prints values from the device list, which is handy to
check that a bench has the boards a job needs before running it:

.. code-block:: bash

   ottu device query uid --dev-list bench.yaml -f features=gpio
