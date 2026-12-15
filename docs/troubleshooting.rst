Troubleshooting
===============

.. note::

   ottu is in an early stage. Invalid inputs, configuration and devices are
   reported as one ``Error: ...`` line and exit with code 2. A problem that happens
   while a test runs is reported as an ``ERROR`` result of that test. Anything
   else is a bug of ottu: it is shown as a Python traceback, followed by ``ottu:
   internal error: ...``, and the command exits with the status ``70`` (not ``1``,
   which means that a test failed). Please report it.

How to read a failed run
------------------------

Two different things can go wrong:

- A **test fails**: the run completes and the test is reported as ``FAIL``.
  Look at the saved output of the test (see :doc:`/reference/output`) and compare
  it with what you expect.
- A **test errors**: ottu could not run or observe the test, for example because
  the build or flash command failed, the device could not be opened, or an
  unexpected error occurred. The test is reported as ``ERROR`` with the cause
  (an unexpected one is shown as ``ExceptionName: message``), and the run goes
  on with the next test.
- The **run itself fails**: ottu stops with an error before running, for
  example because the input is invalid or no device matches. This also stops
  the remaining suites of a plan. The sections below list the common messages.

No device found
---------------

``Suite needs 1 connected devices, but only 0 matched.`` (or *N* and *M*)
   No connected device matches. The message ends with ``Not connected:`` and the
   listed boards that are absent, with their ``uid`` and port, so you know which
   to look for. In a plan, only that suite is reported as ``ERROR`` and the other
   suites still run; the command exits with status ``2`` (``1`` if a test failed
   too). Check, in this order:

   - the board is plugged in and visible to the system;
   - its serial number matches the ``uid`` of the device list
     (``python -m serial.tools.list_ports -v``);
   - your ``--device`` options are not stricter than expected: try
     ``ottu device query uid --dev-list devices.yaml -f ...`` with the same
     filters, which prints the matching connected devices.

``Suite needs N devices, but only M matched.``
   The device list contains fewer matching entries than the run needs. Both
   ``--count`` and ``--jobs`` multiply the number of devices needed. With a plan,
   a suite that the list cannot serve is skipped, except when ``--count`` or
   ``--jobs`` caused it, which ends with ``Suite '...' fits this bench without
   --jobs.``: lower the option.

``Every selected suite was skipped, so nothing can run: ...``, ``The plan has no suite to run ...``
   A run where no suite of the plan can run is an error, so that a job does not
   pass with nothing tested. The first message lists the skipped suites: their
   devices are not in your device list, or ``--device`` conflicts with them. The
   second means that the plan has no suite, or that the selection and
   ``--exclude`` left none.

``Suite '...' was selected by name but cannot run: ...``
   You named this suite exactly, so it is not skipped quietly. The rest of the
   message tells why: too few matching devices in the list, or no ``--device``
   that fits what it requires.

``At least one device is required.``
   There is neither ``--dev-list`` nor ``--device``. Provide one.

``Role '...' needs N connected devices, but only M matched.``
   The same problem for a role suite; each role needs its own devices.

``Device address '...' does not match UID '...': ...``
   The ``address`` and ``uid`` of a device entry do not belong to the same port,
   or the board is on another port. The error stops the run (in a plan, only the
   suite that uses the device). Remove the ``address`` to let ottu find the port
   from the ``uid``.

``Unsupported serial address '...'.``
   Only ``/dev/ttyACM*``, ``/dev/ttyUSB*`` and ``COM*`` ports are supported.

``Invalid device UID '...': use the hexadecimal serial number of the board.``, ``Unsupported device address '...'.``
   A ``uid`` or an ``address`` in the device list, in ``--device`` or in the
   ``requires`` of a plan is malformed. The error is raised when the value is read,
   and names the field, for example ``devices.0.uid``. The ``uid`` is the serial
   number of the board, in hexadecimal digits; a port such as ``COM3`` goes in
   ``address``, not in ``uid``.

``The uid '...' is used by both '...' and '...'.``
   Two entries of the device list have the same ``uid``, so they describe the
   same board. Entries may share a ``name`` but not a ``uid``.

Port permission denied
----------------------

A ``could not open port`` error with ``Permission denied`` means your user may
not use the serial port. On Linux, add your user to the group that owns the
port (``ls -l /dev/ttyACM0``), usually ``dialout``, and log in again.

Tests are not found
-------------------

``Test path '...' does not exist.``, ``Test pattern '...' did not match any files.``
   The selector is not found where ottu looks: the working directory, the project
   root, and the test directories (see :doc:`/user-guide/project-setup`). Run ottu from the
   project root, or give a path.

``Suite '...' of <plan file>: ...``
   An error found while building a suite of a plan starts with the suite and the
   plan file, for example ``Suite 'network' of plan.yaml: Test path 'wifi.ino'
   does not exist.``, so you know which entry to fix. A suite without a ``name``
   is called by its position, ``Suite 2``. Errors that are not about one suite,
   such as an invalid device list, do not carry a suite name.

``Test directory '...' contains no test files.``
   The directory has no files directly inside it. Name the files, or use a glob
   such as ``dir/**/*.ino``.

``No tests were found in the test directories (...) with the include patterns (...).``
   Without test arguments, ottu discovers the tests, and none matched. Check the
   ``test_dirs`` and ``test_include_patterns`` of ``.ottu``. The text
   ``, after the exclusions`` means that ``test_exclude_patterns`` or ``--exclude``
   then removed every test. A run with no test never passes: it stops with this
   error and the exit status ``2``.

``No test directory exists in ...``
   None of the test directories (``test`` and ``tests`` by default, or the
   ``test_dirs`` of ``.ottu``) exists in the working directory or the project
   root. Run ottu from the project, or create the directory.

``Every selected test was excluded.``
   The tests named on the command line were all removed by ``--exclude`` or by
   ``test_exclude_patterns``.

Tests that should not run are run
   Use ``test_include_patterns`` and ``test_exclude_patterns`` in ``.ottu``.
   Typical culprits are ``.exp`` files and the ``results`` directory.

Configuration errors
--------------------

``Unsupported .ottu schema version``, or a validation error naming a field
   ``.ottu``, the device list and plans are checked strictly: unknown keys and
   wrongly typed values are rejected, and ``version`` must be ``1``. The error
   names the offending field.

``Backend command '...': unknown placeholder '{...}'`` (also *positional*, or *attributes and indexes*)
   A command of the backend file uses a placeholder that does not exist, or one
   that cannot be rendered, such as ``{0}``, ``{}`` or ``{name.upper}``. This is
   found when the backend file is loaded, before any test runs. Use one of
   ``{test_path}``, ``{name}``, ``{device}``, ``{address}`` and ``{defines}``
   (see :doc:`/reference/backend-file`), and double the braces of a literal one.

``Backend command '...' has unknown setting(s): ...``
   A command has a key that ottu does not know, usually a typo such as
   ``retrys``. The settings are ``command``, ``status``, ``retries``,
   ``idle_timeout`` and ``extra_args``.

``Backend command '...' is not a valid command line (No closing quotation)``
   The command string has an opening quote without its closing one.

``Unknown backend '...': it is not a built-in backend (...) and no backend file ... exists``
   The ``backend`` setting of ``.ottu`` is neither a built-in name nor an
   existing file. The error names the ``.ottu`` file, the built-in backends, and
   the path where the file was looked for. A relative path is relative to the
   project root.

``<file>: Backend command '...' retries must be a positive integer.``
   Errors in a backend file, and in the ``.ottu`` settings for test directories
   and patterns (``test_dirs``, ``test_include_patterns``,
   ``test_exclude_patterns``), start with the file they come from and name the
   setting by the key used in that file, so you can go straight to it.

``No suite in the plan matches '...'.``
   A name given on the command line does not match any suite name of the plan.

Build or flash fails
--------------------

When the build or flash command fails, ottu does not stop. The test is reported
as ``ERROR`` with the name of the command, for example ``ERROR (flash)``, the
output of the command is saved in the result file of the test, and the steps
after it are not run. Run the same command
by hand to investigate. For ``arduino-cli``, check that the core of the board is
installed and that ``name`` is a valid fully qualified board name.

A command that prints nothing for ``idle_timeout`` seconds is killed and counts
as failed, so the test is an ``ERROR``. If a step is slow without printing, give it a longer ``idle_timeout``
in the backend file (see :doc:`/user-guide/backends`).

``Cannot run '<tool>': No such file or directory.``
   The command of a step, such as ``arduino-cli``, is not installed or is not on
   the ``PATH``. The test is an ``ERROR`` for that step, for example
   ``ERROR (build)``, and the step is not retried. Install the tool, or point the
   backend file to its full path. ``Permission denied`` means the file is not
   executable; that step is retried like any failure.

The device cannot be opened, or is lost while the test runs
   The test is reported as ``ERROR``, with a message such as ``Could not open the
   device: ...`` or ``Lost the connection to the device: ...``, and the other
   tests still run. Check the cable and that no other program, such as a serial
   monitor, holds the port.

No value for the placeholder ``{name}`` (or ``{address}``)
   A backend command uses a placeholder that the device does not provide, for
   example ``{address}`` for a device without a port. The test is an ``ERROR``
   for that step and the other tests still run. Add the value to the device, or
   use a command that does not need it. See :doc:`/user-guide/backends`.

``Warning: TestOutputExporter failed and was ignored: ...``
   The output of a test could not be saved, for example because the ``results``
   directory cannot be created or the disk is full. The run goes on and the
   result is still shown in the terminal; fix the cause to get the files.

Output problems
---------------

The test takes 60 seconds more than expected
   The test does not print the end marker, so ottu waits until the device has
   been silent for 60 seconds (see :doc:`/user-guide/writing-tests`).

``ottu frame token ... does not match ...``
   The firmware printed only the token of an earlier build, never the new one:
   the new build was not flashed, or does not use the build definitions. Check that the ``build``
   command of the backend uses ``{defines}``.

The result is ``UNVERIFIED``
   The test has no ``.exp`` file and prints no Unity summary. Write the test
   with the ``ottu-target`` library (see :doc:`/user-guide/target-libraries`) or
   add an expected-output file.

The result is ``FAIL`` but the output looks right
   An expected-output comparison is exact. The failure details show the diff
   between the expected and the actual output. Look at line endings (``Serial.println``
   sends ``\r\n``) and at the final newline.
