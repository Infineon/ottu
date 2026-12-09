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

.. warning::

   ``ottu run`` currently exits with status ``0`` even when tests fail. A CI job
   that only checks the exit status will not notice failing tests.

Until the exit status reflects the results, check the console output yourself. A
finished suite ends with a summary such as ``> summary : only 2 out of 3 tests
passed``, and a plan ends with a ``> plan summary :`` report that lists the
suites by outcome, including the skipped ones. Each
test line ends with its result (``UNVERIFIED`` may also deserve attention). A
test whose build or flash command failed ends with ``ERROR`` and the name of the
command, for example ``ERROR (flash)``. For example, in a shell script:

.. code-block:: bash

   ottu run --plan plan.yaml --dev-list bench.yaml | tee ottu.log
   if grep -qE ' (FAIL|ERROR)( \(.*\))? *$' ottu.log; then exit 1; fi

An error that is not a test failure, such as an invalid file or a device that is
missing without a plan, stops the run and makes the command exit with the status
``2``. In a plan, a suite whose listed devices are not connected is reported as
``ERROR``, the other suites still run, and the command exits with the status
``1``. A build or flash command that fails does not stop the run.

Scripting with the device list
------------------------------

``ottu device query`` prints values from the device list, which is handy to
check that a bench has the boards a job needs before running it:

.. code-block:: bash

   ottu device query uid --dev-list bench.yaml -f features=gpio
