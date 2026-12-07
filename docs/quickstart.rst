Quick start
===========

This tutorial runs one test on one target device, from an empty directory to a
``PASS``. It takes a few minutes once the prerequisites are in place.

Prerequisites
-------------

Follow :doc:`installation` to install ottu, check the installation, and set up
the appropriate backend tools. This tutorial also needs:

- A **target device** that is supported by the chosen backend

Create the project
------------------

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      Create a directory with this layout:

      .. code-block:: text

         my-project/
         ├── .ottu
         ├── devices.yaml
         └── tests/
             └── hello-universe/
                 ├── hello-universe.ino
                 └── hello-universe.ino.exp

      The test is an Arduino sketch that prints a line.
      ``tests/hello-universe/hello-universe.ino``:

      .. code-block:: cpp

         void setup() {
           Serial.begin(115200);
           Serial.print("Hello, universe!\n");
         }

         void loop() {
         }

      Next to it, the file ``tests/hello-universe/hello-universe.ino.exp`` holds the
      output the test must produce, which is a single line:

      .. code-block:: text

         Hello, universe!

      Because its name is the test name followed by ``.exp``, ottu compares the output
      of the test with the ``.exp`` file content (see :ref:`concepts-output`).

      The project configuration, ``.ottu``, tells ottu to build with ``arduino-cli``,
      to treat ``.ino`` files as tests, and not to treat the ``.exp`` files as tests:

      .. code-block:: yaml

         version: 1

         backend: arduino-cli

         test_dirs:
           - tests

         test_include_patterns:
           - "**/*.ino"

         test_exclude_patterns:
           - "**/*.exp"

Describe your device
--------------------

ottu finds your target device by its serial number. List the serial ports with their
details, including the serial number, using pyserial, which is installed with
ottu:

.. code-block:: bash

   python -m serial.tools.list_ports -v

Write the serial number in ``devices.yaml``, with the name that the backend
uses for the target device:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         version: 1

         devices:
           - name: arduino:avr:uno
             uid: 7583335393435130E051

You can check that ottu sees the target device. With the target device connected, this prints its
name; Otherwise, nothing is printed:

.. code-block:: bash

   ottu device query name --dev-list devices.yaml

Run the test
------------

From the project directory:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --dev-list devices.yaml hello-universe

ottu builds the test, uploads it to the board, reads its output and prints:


.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: text

         ─────────────────────────────────────────────────
         > suite : Test run
         ─────────────────────────────────────────────────
         > device [1]
           name    : arduino:avr:uno
           uid     : 7583335393435130E051
           address : /dev/ttyACM0
         - - - - - - - - - - - - - - - - - - - - - - - - -
         [1] hello-universe/hello-universe.ino  PASS
         - - - - - - - - - - - - - - - - - - - - - - - - -
         1 passed
         ─────────────────────────────────────────────────

While the test runs, its line shows each step: ``connecting``, ``building``,
``building``, ``programming`` and ``executing``. The port in your output will differ.

.. note::

   This test does not use the ottu output markers (see :ref:`concepts-output`),
   so ottu cannot tell when the output ends. It waits until the device has been
   silent for the idle period (60 seconds) before it reports the result.

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      The output of the test has been saved to
      ``tests/results/hello-universe/hello-universe.ino.out``.


Try variations
--------------

Run every test of the project, found automatically in ``tests``:

.. code-block:: bash

   ottu run --dev-list devices.yaml

Make the test fail by changing the expected output, then run it
again. The result is now ``FAIL``.

Skip the device list and describe the device on the command line:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --device name=arduino:avr:uno,address=/dev/ttyACM0 hello-universe

Write a real test with the ottu-target library
----------------------------------------------

The test above prints a line and relies on an expected-output file. For real
tests, use the ``ottu-target`` library.
It provides test macros, reports the result with a Unity summary, and marks where the output ends, so
ottu does not wait for the idle period (60 seconds). 

Install it:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         arduino-cli lib install ottu-target

      Create ``tests/basic/basic.ino``:

      .. code-block:: cpp

         #include "ottu.hpp"

         OTTUNITY_TEST(does_truth_exist) {
             TEST_ASSERT_TRUE(true);
         }

         OTTUNITY_RUN();

      No ``.exp`` file is needed. Run it with ``ottu run --dev-list devices.yaml
      basic``. See :doc:`user-guide/target-libraries` for more.


Next steps
----------

- Learn the more about ottu :doc:`concepts`.
- Run several tests on several boards, repeat them, or run them in parallel.
  See :doc:`user-guide/running-tests`, or the options listed in
  ``ottu run --help``.
