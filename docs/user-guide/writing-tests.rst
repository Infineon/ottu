Writing tests
=============

For ottu, a test is a program that runs on the device and prints its outcome on
the serial port. This page explains how that output turns into a result, so you
can write tests ottu understands. See :ref:`concepts-output` for the summary.

The serial connection is opened at 115200 baud, so the test must print at that
rate.

Choosing how a test is judged
-----------------------------

ottu picks, for each test, one of two ways to judge its output:

1. **Expected output**, when a file named like the test with ``.exp`` appended
   exists next to it.
2. **Unity summary**, otherwise.

If neither applies, the result is ``UNVERIFIED``: the test ran, its output was
saved, but ottu cannot tell whether it is right.

Expected output
~~~~~~~~~~~~~~~

The ``.exp`` file contains exactly what the test must print. The comparison is
line by line and exact: the text, the order, the line endings and the final
newline all count. The result is ``PASS`` when the captured output is identical
and ``FAIL`` otherwise.

For example:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      A test ``uart.ino`` that prints

      .. code-block:: cpp

         Serial.print("Hello, universe!\n");

      is matched by an ``uart.ino.exp`` file whose only content is the line
      ``Hello, universe!`` followed by a newline.

      Mind the line ending the test sends. On Arduino, ``Serial.println()`` ends
      the line with ``\r\n``, which only matches an ``.exp`` file saved with the
      same line ending. The examples here print ``\n`` explicitly.

This suits tests whose output is deterministic. Anything that varies between
runs, such as timestamps or addresses, must not be printed.

Unity summaries
~~~~~~~~~~~~~~~

Tests written with the `Unity <https://www.throwtheswitch.org/unity>`_ framework
end with a summary line. The ``ottu-target`` libraries produce Unity output (see
:doc:`target-libraries`):

.. code-block:: text

   3 Tests 0 Failures 0 Ignored

ottu reads the last such line. The result is ``FAIL`` if the number of failures
is above zero, and ``PASS`` otherwise. Without a summary line the result is
``UNVERIFIED``.

Separating test output from other output
----------------------------------------

Boards often print text that is not part of the test, such as a boot banner. To
keep it out of the comparison, the test can enclose its output between markers:

.. code-block:: text

   === ottu begin <token> ===
   Hello, universe!
   === ottu end <token> ===

ottu discards everything printed before the begin marker, keeps what is between
the markers, and ends the test as soon as it sees the end marker, instead of
waiting for the device to go quiet. Without the markers the test only ends after
the device stays silent for 60 seconds.

The ``<token>`` is a fresh identifier generated for each run. ottu hands it to
the build so the firmware can print it back. Markers with a
different token that arrive before the begin marker are output of an earlier run
still waiting in the serial port, and are skipped. If the markers of the new run
never arrive, or its end marker carries a different token, the firmware on the
board is not the one just built, and the run stops with an error.

What the target must do
~~~~~~~~~~~~~~~~~~~~~~~

Printing the markers is the job of code running on the target, which the
:doc:`target libraries <target-libraries>` do. To support it, ottu adds these definitions to every build:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Definition
     - Meaning
   * - ``OTTU_FRAMED_OUTPUT_ENABLED=1``
     - Output framing is enabled.
   * - ``OTTU_TEST_FRAME_TOKEN=<token>``
     - The token to print in both markers.

They reach the compiler only if the build command of the backend uses the
``{defines}`` placeholder. See :doc:`backends`.

The companion target libraries print the markers and the Unity output for you
(see :doc:`target-libraries`). A test that does not print markers still works,
with the 60-second wait described above.

Tips
----

- Keep tests short and deterministic, and print only what you want to compare.
- Keep ``.exp`` files out of the tests: add ``**/*.exp`` to
  ``test_exclude_patterns`` (see :doc:`project-setup`).

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      Give the test directory the same name as the test file, as ``arduino-cli``
      requires for Arduino sketches.
