Running tests
=============

``ottu run`` builds, flashes and runs tests. This page covers its common uses.
Every option is listed in :doc:`/reference/cli`.

Run all tests
-------------

.. code-block:: bash

   ottu run --dev-list devices.yaml

ottu discovers the tests of the project (see :doc:`project-setup`) and runs them
one after another on the first connected device of the list.

Run chosen tests
----------------

Name the tests to run. Each argument is a file, a directory, or a glob pattern:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --dev-list devices.yaml hello-world
         ottu run --dev-list devices.yaml uart/uart.ino gpio
         ottu run --dev-list devices.yaml 'wifi/**/*.ino'

Leave tests out with ``--exclude`` (``-x``), which takes the same kind of
argument and can be repeated:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --dev-list devices.yaml -x 'wifi/**/*.ino'

An argument that matches no file is an error. Files matching the
``test_exclude_patterns`` of ``.ottu`` are always left out.

Choose the devices
------------------

Use ``--device`` to restrict the boards a run may use. See
:doc:`devices` for the syntax.

.. code-block:: bash

   ottu run --dev-list devices.yaml --device features=gpio gpio

By default all the tests of a run share one device. The suite starts when the
device is acquired, and fails if there is no connected device that matches.

Repeat tests: ``--count``
-------------------------

``--count N`` (``-c N``) runs each test ``N`` times, at the same time, on ``N``
different devices:

.. code-block:: bash

   ottu run --dev-list devices.yaml --count 3 hello-world

This needs ``N`` matching connected devices, and fails with an error if
fewer are available. It is useful to check that a behavior is the same on several
boards, or to run a test against several units together.

Run in parallel: ``--jobs``
---------------------------

``--jobs J`` (``-j J``) splits the tests among up to ``J`` jobs that run at the
same time, each on its own device:

.. code-block:: bash

   ottu run --dev-list devices.yaml --jobs 2

Each job runs its own share of the tests one after another. With ``--count`` as
well, each job also needs ``N`` devices of its own, so the run needs ``J × N``
devices. The number of jobs actually used cannot exceed the number of tests.

Retry failed tests: ``--retries``
---------------------------------

Use ``--retries N`` to allow up to ``N`` additional whole-test attempts after a
test returns ``FAIL`` or ``ERROR``. The default is 0, so tests run once:

.. code-block:: bash

   ottu run --dev-list devices.yaml --retries 2 hello-world

Each attempt reconnects to the device and runs the complete backend sequence
before observing output. A ``PASS`` or ``UNVERIFIED`` result is final.
In repeated and distributed runs, each test/device execution retries
independently. In a role-based run, if any role returns ``FAIL`` or ``ERROR``,
all roles run together again so the next attempt remains a coordinated
scenario.

This option is separate from the backend file's per-command ``retries``:
backend commands may retry within each whole-test attempt.

Run multi-device tests with roles
---------------------------------

Some tests need several devices that cooperate, such as a server and its
clients. Mark each test with the **role** it plays by writing ``role=test``:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --dev-list devices.yaml \
             server=server/server.ino client=client/client.ino \
             --device role=server,name=infineon:psoc6:cy8ckit_062s2_ai \
             --device role=client,name=arduino:avr:uno \
             --count client=2

All the roles start together. Each role has its own device or devices, and a
device serves one role only. In this example the server runs on one board and the
client on two (``client=2``), so three devices are needed.

The rules for roles are:

- Every test argument has a role, and a role is used once; each role names one
  test file, not a directory or a pattern.
- ``--device`` either appears once without role, in which case it applies to every
  role, or once for each role.
- ``--count`` takes ``role=count`` pairs, separated by commas, for the roles that
  need more than one device; the others get one.
- ``--exclude`` and ``--jobs`` cannot be used.

Run a test plan
---------------

For repeated work, describe the suites in a file and use ``--plan``. See
:doc:`test-plans`.

Read the results
----------------

While tests run, ottu shows a line per test with its current status. When it
ends, the result of each test (``PASS``, ``FAIL``, ``UNVERIFIED`` or ``ERROR``)
and a summary are shown. A test whose backend command failed is an ``ERROR`` and
shows the command next to the result, for example ``ERROR (flash)``. After the
summary, a ``> failure details:`` section repeats each failed or errored test with the
output that made it fail, so the cause is visible without opening a file (see
:doc:`/reference/output`). The complete output of each test is saved under the
``results`` directory (see :doc:`project-setup`).

.. note::

   Paths given to ``--dev-list`` and ``--plan`` of ``ottu run`` are relative to
   the directory the command is started from, while tests are found relative to
   ``--working-dir`` when it is given.
