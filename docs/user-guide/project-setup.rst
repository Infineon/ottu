Setting up a project
====================

This page shows how to organize a project so that ottu can find its tests and
know how to build them. For a hands-on example, see the :doc:`/quickstart`.

Project layout
--------------

A project is a directory with a ``.ottu`` file at its root. A typical layout
looks like this:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: text

         my-project/
         ├── .ottu               project configuration
         ├── devices.yaml        the boards you own (device list)
         ├── plan.yaml           optional test plan
         └── tests/
             ├── gpio/
             │   └── gpio.ino
             └── uart/
                 ├── uart.ino
                 └── uart.ino.exp

You can run ottu from the project root or from any directory below it, because
ottu looks for ``.ottu`` upwards from the current directory.

The ``.ottu`` file
------------------

The project file selects the backend and tells ottu where the tests are:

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

See :doc:`/reference/project-file` for every key. A few choices matter in
practice:

``backend``
   Name of a built-in backend or path to your own backend file. See
   :doc:`backends`.

``test_dirs``
   Where tests are searched. Defaults to ``test`` and ``tests``. Only the
   directories that exist are used.

``test_include_patterns``
   Restrict what counts as a test when ottu *discovers* tests, for example to
   the file extension of your tests. The default, ``**/*``, treats every file as
   a test, including support files and expected-output files.

``test_exclude_patterns``
   Files that must never be run, even when named explicitly or selected as part
   of a directory. Add ``**/*.exp`` when you use expected-output files.

How tests are found
-------------------

When you run ``ottu run`` without test arguments, ottu discovers the tests: it
searches every test directory, recursively, for files matching the include
patterns, and drops those matching the exclude patterns. The test directories
are looked for under the working directory and under the project root.

When you pass test arguments, each one may be a file, a directory (its files,
not recursing), or a glob pattern. A relative argument is searched, in this order,
in the working directory, in the project root, and in the test directories of
both. This lets you write ``hello-universe`` instead of the full path of the
test file from the project root.

See :doc:`running-tests` for the options that select tests and devices.

Where results go
----------------

The output of each finished test is written below a ``results`` directory inside
the first test directory (``tests/results`` in the layout above). It is
generated content, so you will probably want to keep it out of version control:

.. code-block:: text

   # .gitignore
   tests/results/

Because ``results`` sits inside a test directory, a project that uses the default
include pattern ``**/*`` would pick the result files up as tests on the next
discovery. Using ``test_include_patterns`` that select only your test files, such
as by their file extension, avoids this.

Without a project file
----------------------

ottu also works in a directory without a ``.ottu`` file. It then uses the defaults
(test directories ``test`` and ``tests``, every file a test) and the ``debug``
backend, which does not build anything. This is enough to try the command line,
but a real project needs a ``.ottu`` file.
