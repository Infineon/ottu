Introduction
============

This page introduces ottu (On-Target Testing Utility). It covers:

- **Motivation**: the problems of testing embedded software on real hardware,
  and why ottu exists.
- **Key features**: what ottu offers.
- **How it works**: the steps ottu goes through to run a test, from selecting it
  to reporting its result.
- **Current scope**: what ottu supports today.

.. warning::

   ottu is under active development (alpha). Commands, options and file
   formats may change between releases.

Motivation
----------

If you have worked on professional embedded products, you may recognize
yourself in this illustration of the embedded developer journey:

.. figure:: img/edev-journey.jpeg
   :alt: The embedded developer journey (AI-generated illustration)
   :align: center
   :figclass: image-spaced

   Do not take technical diagrams and text literally. It is just an AI
   generated depiction 😉

Traditionally, every new embedded project comes with its own software framework
and, if anything, its own ad-hoc testing tools and flow. The team fills the gaps
to build a complete test infrastructure, reusing the concepts, tools and
knowledge it already has. As a result, every team and project ends up creating
its own ad-hoc testing framework and workflow.

This may be acceptable for a single hardware platform and a single toolchain. It
quickly becomes unmanageable when several platforms and toolchains are involved,
and leads to duplicated effort, inconsistent testing practices and a growing
maintenance burden.

Things get even harder when you want automated hardware-in-the-loop (HIL)
testing, where tests run continuously (CI) on several devices without manual
intervention. It often requires extra test equipment and complex orchestration
to manage many devices at once, which adds to the complexity and the maintenance
efforts.

**ottu aims to tackle these challenges by supporting a harmonized on-target testing
workflow applicable to any embedded software project, framework,
toolchain or hardware platform**.

It is an initiative of the
`Infineon makers team <https://www.infineon.com/infineon-for-makers>`_. ottu is young and still evolving. If you face the same challenges, we invite you
to contribute by trying it, sharing your feedback, and helping us to extend it to new embedded ecosystems and use cases (see :doc:`/contributing`).

Key features
------------

- **One command from source to verdict.** For every test, ottu builds it,
  flashes it, captures the output the device prints, and reports ``PASS``,
  ``FAIL`` or ``UNVERIFIED``.
- **Companion firmware libraries.** ``ottu-target`` (C) and
  ``arduino-ottu-target`` let you write on-target tests with a few macros and
  print their results the way ottu reads them
  (see :doc:`user-guide/target-libraries`).
- **Toolchain agnostic.** Building and flashing are delegated to a *backend*.
  ottu has built-in backends, such as ``arduino-cli``, and you can add your own
  with a short YAML file (see :ref:`concepts-backend`).
- **Device catalog.** Describe your boards once (name, serial number, features)
  and select them by name, serial number, port or feature
  (see :ref:`concepts-device`).
- **Several ways to judge a test.** The output is compared with an expected
  output file, or interpreted as a `Unity <https://www.throwtheswitch.org/unity>`_
  test summary (see :ref:`concepts-output`).
- **Flexible execution.** Run each test once, repeat it on several devices at the
  same time, spread the tests over several devices in parallel, or run
  cooperating tests on different devices together, such as a server and its
  clients (see :ref:`concepts-suite`).
- **Test plans.** Group tests into named suites in a plan file, with the devices
  each one requires(see :ref:`concepts-plan`).
- **Readable results.** Live progress in the terminal, and the captured output
  of every test saved to a file.

How it works
------------

Given a test, a device and a backend, ottu goes through the following steps:

.. figure:: img/simplified-test-ottu-flow.png
   :alt: Simplified test flow in ottu
   :align: center
   :figclass: image-spaced

1. **Select tests.** Test files are looked up from what you pass on the command
   line, or discovered in the project's test directories.
2. **Select devices.** Devices are matched against the device list and what you
   asked for, and only devices that are currently connected are used.
3. **Connect.** The serial connection to the device is opened.
4. **Build and flash.** The backend builds the test and programs the device.
5. **Execute.** The test runs on the device while ottu reads its output.
6. **Report.** The output is interpreted, a result is printed, and the output is
   saved.

The :doc:`quickstart` walks through this with a real board, and
:doc:`concepts` explains each element in detail.

ottu has two sides. The command-line tool described in this documentation runs
on your computer. On the board, the test is firmware that prints its result on
the serial port; the ``ottu-target`` libraries help to write it (see
:doc:`user-guide/target-libraries`).

Current scope
-------------

- **Supported interfaces.** Devices are reached through a **serial port**. Test output is read from it. Future enablement may include other communication interfaces such as USB or network connections.
- **Supported test-result formats.** The default test-result interpretation targets **Unity** summaries and
  **expected-output** files. Extensions to other test-result formats may be added in the future.
- **Backend selection.** A project uses **one backend**, chosen in its configuration file. Support for multiple backends or dynamic backend selection may be considered in future versions.
