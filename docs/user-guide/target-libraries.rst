Target libraries
================

ottu runs on your computer, but the tests run on the board. Companion libraries
provide the firmware side, so that tests are easy to write and report their
results in the way ottu understands:

``ottu-target``
   A C library, hosted at https://github.com/Infineon/ottu-target. It offers a
   test fixture called **ottunity**, based on the
   `Unity <https://www.throwtheswitch.org/unity>`_ test framework, and the
   definitions of the output markers. It is independent of any platform.

A port adapts ``ottu-target`` to a platform and its toolchain:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      ``arduino-ottu-target`` is an adaptation of ``ottu-target`` for Arduino,
      hosted at https://github.com/Infineon/arduino-ottu-target. It is published
      in the Arduino library registry under the name ``ottu-target``, and
      provides what a sketch needs to run tests and print their results on
      ``Serial``.

.. note::

   The libraries are under development, like ottu. This page summarizes how
   they work with ottu; see their repositories for their complete and current
   documentation.

How they fit with ottu
----------------------

The libraries produce the output that ottu reads (see :ref:`concepts-output`):

- The test results are printed as **Unity** output, including the summary line
  (``3 Tests 0 Failures 0 Ignored``) from which ottu derives ``PASS`` or
  ``FAIL``. No ``.exp`` file is needed.
- The output is enclosed in the **framing markers**
  ``=== ottu begin <token> ===`` and ``=== ottu end <token> ===``. ottu knows
  that the run has ended as soon as it reads the end marker, and does not wait
  for the 60 seconds of silence.
- The **token** of the markers comes from the build definition
  ``OTTU_TEST_FRAME_TOKEN``, which ottu generates and passes to the build for
  every run (through ``{defines}``, see :doc:`backends`). The firmware prints it
  back, which proves the output belongs to the firmware that ottu has just built.
- The libraries read the other definition ottu passes,
  ``OTTU_FRAMED_OUTPUT_ENABLED=1``, and use the same default markers as ottu.
- The serial port runs at 115200 baud by default, as ottu expects.

Both sides agree on these names, so with a built-in backend and its matching
port nothing needs to be configured for them to work together.

.. warning::

   ottu reads the serial port at 115200 baud and cannot change it. Do not change
   the baud rate of the target library in tests run with ottu.

For a platform without a port, describe the build and flash commands in a backend
file (see :doc:`backends`), using ``{defines}`` so that the token reaches the
compiler.

Where to find more
------------------

How to install, use and configure the libraries is documented in their
repositories.

``ottu-target``
   The `README <https://github.com/Infineon/ottu-target#readme>`__ describes:

   - the **ottunity** API: the macros that declare tests, groups, setup and
     teardown, with an example;
   - the configuration through ``ottunity_config.h``, such as the limits on
     groups and tests;
   - how to send the Unity output to the UART of an embedded target;
   - the framed test output: the markers, and how to add a token or disable
     them;
   - how to build the library with CMake, and the toolchain requirements;
   - how ottunity relates to the Unity fixture.

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      ``arduino-ottu-target``
         The `README <https://github.com/Infineon/arduino-ottu-target#readme>`__
         describes:

         - how to install the library with ``arduino-cli`` and the Arduino IDE;
         - how ``OTTUNITY_RUN()`` provides the Arduino ``setup()`` and
           ``loop()`` functions;
         - how to override the baud rate, the framing and the token at compile
           time with ``arduino-cli --build-property``;
         - the ``examples/`` directory, also available from the Arduino IDE
           under **File > Examples > ottu-target**.

      With ``arduino-cli``, the built-in ottu backend passes the build
      definitions to the compiler through the ``compiler.cpp.extra_flags``
      build property (see :doc:`backends`).

Tested boards
~~~~~~~~~~~~~

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      The continuous integration of the Arduino library compiles its examples
      for these boards, which gives an idea of what is supported:

      - ``esp32:esp32:featheresp32``
      - ``arduino:avr:mega``
      - ``arduino:renesas_uno:minima`` and ``arduino:renesas_uno:unor4wifi``
      - ``arduino:samd:mkrzero``
      - ``infineon:psoc6:cy8ckit_062s2_ai``
      - ``infineon:xmc:kit_xmc11_boot_001``, ``infineon:xmc:kit_xmc14_2go`` and
        ``infineon:xmc:kit_xmc47_relax``

      The library declares no architecture restriction, but check that the
      memory of your board is enough for the tests.

Related reading
---------------

- :doc:`writing-tests` for how ottu interprets the output.
- :ref:`custom-target` for the conventions that the libraries implement.
