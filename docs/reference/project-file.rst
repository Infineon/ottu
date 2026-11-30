Project file
============

The project file is named ``.ottu`` and sits at the root of the project. It is
YAML. See :ref:`concepts-project` for how it is found.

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

Keys
----

Unknown keys are rejected, and values must have the exact type given.

.. list-table::
   :header-rows: 1
   :widths: 25 15 20 40

   * - Key
     - Type
     - Default
     - Description
   * - ``version``
     - integer
     - required
     - Schema version. The only supported value is ``1``.
   * - ``backend``
     - string
     - required
     - Name of a built-in backend (``arduino-cli`` or ``debug``), or path to a
       backend file (see :doc:`backend-file`). Not empty.
   * - ``test_dirs``
     - list of strings
     - ``[test, tests]``
     - Directories where tests are searched, relative to the working directory
       and to the project root. Directories that do not exist are ignored.
   * - ``test_include_patterns``
     - list of strings
     - ``["**/*"]``
     - Glob patterns, relative to a test directory, of the files discovered as
       tests. At least one is required.
   * - ``test_exclude_patterns``
     - list of strings
     - ``[]``
     - Glob patterns of files that are never run as tests.

Patterns must be non-empty, relative, and must not contain ``..``. ``**`` matches
any number of directories.

Defaults without a project file
-------------------------------

If no ``.ottu`` file is found, ottu behaves as if it contained ``version: 1`` and
``backend: debug``, with the defaults above.
