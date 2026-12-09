Test plan
=========

A test plan is a YAML file, given to ``ottu run`` with ``--plan``. See
:ref:`concepts-plan` and :doc:`/user-guide/test-plans`.

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         version: 1
         suites:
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

Unknown keys are rejected anywhere in the file, and values must have the exact
type given.

Top level
---------

``version``
   Schema version. Must be the integer ``1``.

``suites``
   List of suites, in the order they run. Defaults to an empty list.

Suite
-----

.. list-table::
   :header-rows: 1
   :widths: 15 25 60

   * - Key
     - Type
     - Description
   * - ``name``
     - string
     - Name of the suite, used to select it on the command line. Suites without
       a name are called ``Suite N`` by their position among the selected
       suites, and cannot be selected.
   * - ``tests``
     - string or list
     - The tests of the suite. Each item is a test selector (a string), or a
       *role test* (a mapping). A single string is the same as a list of one.
   * - ``exclude``
     - string or list
     - Selectors of tests to leave out. A single string is the same as a list of
       one.
   * - ``count``
     - integer, at least 1
     - Number of devices (replicas) that run each test. It cannot be combined
       with role tests, which have their own ``count``.
   * - ``requires``
     - mapping
     - What the suite needs to run. See below.

Role test
~~~~~~~~~

A mapping with:

``role``
   The role of the test. Required, not empty.

``test``
   The test selector. Required, and it must name a single file.

``count``
   The number of devices of this role. At least 1; defaults to 1.

A suite with a role test cannot have plain tests, and cannot use the ``exclude``
key.

``requires``
~~~~~~~~~~~~

``device``
   The devices the suite needs, as a mapping or a list of mappings (alternatives).
   Each mapping may contain:

   ``name``, ``uid``, ``address``
      Strings, as in the device list.

   ``features``
      A list of features that the device must have. Must be a list, even for a
      single feature.

   ``role``
      The role the device is for. Without it, the device applies to every role.

   ``identifier`` is not allowed.

A suite is skipped when the device list has too few devices matching what it
requires. A suite whose devices are listed but not connected is reported as
``ERROR`` instead; see :doc:`/user-guide/test-plans`.
