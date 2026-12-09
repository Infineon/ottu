Output and results
==================

Test status and result
----------------------

A test goes through these statuses, shown live in the terminal. The backend
statuses come from the ``status`` of each backend command, so a custom backend
can report its own:

.. list-table::
   :widths: 20 80

   * - ``connecting``
     - The connection to the device is opened.
   * - ``building``
     - The backend builds the test (default for the build command).
   * - ``programming``
     - The backend programs the device with the build (default for the flash
       command).
   * - ``executing``
     - The test runs and ottu reads its output.
   * - ``done``
     - The output has been read and interpreted.

Once ``done``, the status is replaced in the report by the result:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Result
     - Meaning
   * - ``PASS``
     - The output matches the expected output, or its Unity summary reports no
       failure.
   * - ``FAIL``
     - The output does not match, the Unity summary reports failures, or the
       output was framed and truncated (see below).
   * - ``UNVERIFIED``
     - There is no expected-output file and no Unity summary.
   * - ``ERROR``
     - ottu could not run or observe the test: a backend command failed or timed
       out, the device could not be opened or was lost while it was read, or an
       unexpected error stopped the test.

A suite skipped by a test plan is reported with ``SKIP``. A suite of a plan that
cannot start because its listed devices are not connected is reported with
``ERROR`` and the reason, and the next suites still run. The summary of a suite
is a line that starts with ``> summary :`` and a verdict: ``all 3 tests passed``,
``only 2 out of 3 tests passed``, ``all 3 tests failed``, ``all 3 tests errored``
or, when no test passed and the results are mixed, ``none of the 3 tests
passed``. In a terminal, the counts of passed tests are green and the counts of
failed or errored tests are red.

At the end of a plan (``--plan``), ottu prints a final report, framed by double
lines (``═``) and headed ``> plan summary :``, with the same kind
of verdict on the suites, for example ``> plan summary : only 2 out of 4 suites
passed``. Unless every suite passed, the suite names follow in lines grouped as
``passed``, ``skipped``, ``unverified``, ``incomplete``, ``failed`` and
``errored``. A suite is ``failed`` if one of its tests failed, ``errored`` if one
errored or it could not start, ``incomplete`` if one did not reach a result, and ``unverified`` if one
is unverified or it has no tests. Passed is green, skipped and unverified are
yellow, incomplete is grey, and failed and errored are red.

How the result is derived
-------------------------

1. If a file named ``<test>.exp`` (the test file name followed by ``.exp``)
   exists next to the test, the lines of the output must equal those of that file,
   including line endings. The result is ``PASS`` or ``FAIL``.
2. Otherwise the last line of the output that has the form
   ``<n> Tests <n> Failures <n> Ignored`` is used: ``FAIL`` if the number of
   failures is above zero, ``PASS`` otherwise.
3. Otherwise the result is ``UNVERIFIED``.

Reading the output
------------------

ottu reads the serial port line by line at 115200 baud until the end marker is
read, or until the device has sent nothing for 60 seconds.

Framing markers
~~~~~~~~~~~~~~~

With the default markers, the test output is enclosed in these two lines:

.. code-block:: text

   === ottu begin <token> ===
   === ottu end <token> ===

Surrounding whitespace is ignored, and the token may be omitted from a marker,
in which case it is not checked.

- Lines before the begin marker are discarded.
- Lines after the end marker are not read.
- A begin marker without an end marker (the output is *truncated*) gives
  ``FAIL``.
- A marker with a token other than the one in the build stops the run with an
  error.
- Without any marker, all lines are kept.

The expected-output file may itself contain the markers; they are processed in
the same way.

Result files
------------

The output of each finished test is written to a file. Its location is:

``<results>/<test path relative to its test directory>.out``

where ``<results>`` is the ``results`` directory in the first test directory
that exists (under the working directory, then under the project root), or in
the working directory when there is none. A test outside of the test directories
is placed by its path relative to the project root, or by its file name. Each line
of the output ends with a newline.

Console report
--------------

For each suite, ottu prints:

- a heading with the suite name, only for the suites of a plan (``--plan``);
- the devices used, numbered, with their ``name``, ``uid`` and ``address``;
- one line per test, showing the path of the test relative to the working
  directory (without a leading ``test`` or ``tests`` directory) and its status
  or result;
- a summary line with the verdict on the tests;
- when a test failed or errored, a ``> failure details:`` section, described below.

After the last suite of a plan, ottu prints the final report described above.

Each test line starts with the number of its device, such as ``[2]``.

Failure details
~~~~~~~~~~~~~~~

After the summary, ottu prints for each failed or errored test its line (the path of the
test and the result, for example ``ERROR (build)``) followed by the output that
decided the result, in a block quoted with a ``│`` margin and labelled with its
source:

.. code-block:: text

   > failure details:
   - - - - - - - - - - - - - - - - - - - - - -
   server/server.ino  ERROR (build)
     ┌ build output
     │ server.ino:6:5: error: 'asdf' was not declared in this scope
     │       6 |     asdf
     │         |     ^~~~
     │ ... output omitted ...
     │ Error during build: exit status 1
     └

- The label is the name of the backend command that failed (``build output``,
  ``program output``), ``device output`` when the test ran on the device, or
  ``error`` when ottu could not open or read the device, in which case the
  block holds the message. A
  backend command that was killed after ``idle_timeout`` is labelled
  ``(timed out)``, for example ``program output (timed out)``.
- The output of a failed backend command is shortened to the lines that mention
  an error or a failure, with the line before and the two lines after each of them.
  ``... output omitted ...`` marks each place where lines were left out. When no
  line looks like an error, all the lines are shown. The output of the device is
  always shown in full.
- A test that failed against its ``<test>.exp`` file shows a unified diff
  labelled ``output diff (expected → actual)`` instead of the device output:
  lines starting with ``-`` are expected but missing, and lines starting with
  ``+`` were printed but not expected. A carriage return is shown as ``\r``.
- The complete output is always saved in the result file of the test (see
  `Result files`_).
