Test plans
==========

A test plan describes several suites in a file, with the devices each one
requires. You can then run all of them, or some, with one command:

.. code-block:: bash

   ottu run --plan plan.yaml --dev-list devices.yaml

See :ref:`concepts-plan` for the idea, and :doc:`/reference/test-plan` for the
format. This page shows how plans are used.

Writing a plan
--------------

A plan has a ``version`` and a list of ``suites``:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         version: 1

         suites:
           - name: hello-universe
             tests:
               - hello-universe
             requires:
               device:
                 features:
                   - gpio

           - name: hello-world
             tests:
               - hello-world

           - name: network
             tests:
               - role: server
                 test: server/server.ino
               - role: client
                 test: client/client.ino
                 count: 2
             requires:
               device:
                 name: infineon:psoc6:cy8ckit_062s2_ai

``tests`` lists test selectors, which follow the rules of
:doc:`project-setup`, and test entries with a ``role`` for multi-device suites;
a role test can also carry a ``count``. A suite with roles must give a role to
all its tests.

``requires.device`` describes the boards the suite needs, with the same fields as
a device (``name``, ``uid``, ``address``, ``features``) and an optional ``role``.
A list of devices means alternatives. In a role suite, requirements without a
``role`` apply to every role.

Running a plan
--------------

The suites run one after another, in the order of the plan. Each gets its own
heading and summary in the output. The test arguments of ``ottu run`` now select
suites **by name**, and accept glob patterns; ``--exclude`` leaves suites out:

.. code-block:: bash

   ottu run --plan plan.yaml --dev-list devices.yaml 'hello-*'
   ottu run --plan plan.yaml --dev-list devices.yaml -x network

Naming a suite that does not exist is an error. Suites without a ``name`` run
as ``Suite 1``, ``Suite 2`` and so on, but cannot be selected.

Skipped suites
--------------

A suite is **skipped**, with a ``SKIP`` heading, when the devices it requires
are not enough, that is, when the device list has fewer matching devices than the
suite needs. A plan can therefore describe every bench of your lab, and each
bench runs only the suites it has boards for. In the plan above, the ``network``
suite is skipped on a bench without a board of the name it requires.

The device list is what counts, not what is plugged in. A suite whose boards are
listed but not connected is not skipped, but fails when it starts, and the suites after it do not run.

Combining a plan with command options
-------------------------------------

The options of ``ottu run`` adjust the plan:

``--device``
   Narrows which suites run and on what. Each ``--device`` is combined, as an
   additional condition, with every device a suite requires. A suite for which
   the combination is impossible, such as a different ``name``, or that has too
   few matching devices, is skipped. For example, with ``--device features=gpio``
   every suite uses only ``gpio`` boards, and a suite that requires another board
   name is skipped.

``--count``
   Replaces the count of the suites. A plain number replaces every count; with
   ``role=count`` pairs, only those roles are replaced.

``--jobs``
   Applies to every suite.
