Describing and selecting devices
================================

ottu needs to know which boards it may use. You describe them once in a *device
list* and then select among them with ``--device``. See :ref:`concepts-device`
for the vocabulary.

The device list
---------------

The device list is a YAML file, conventionally called ``devices.yaml``:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         version: 1

         devices:
           - name: infineon:psoc6:cy8ckit_062s2_ai
             uid: 0D170C5A012D2400
             features:
               - irrelevant-feature

           - name: infineon:psoc6:cy8ckit_062s2_ai
             uid: 191C0C5A012D2400

           - name: infineon:psoc6:cy8ckit_062s2_ai
             uid: 1106035A012D2400
             features:
               - gpio

           - name: arduino:avr:uno
             uid: 7583335393435130E051

Several entries can have the same ``name``, as long as their ``uid`` differs.
See :doc:`/reference/device-list` for the format.

Finding the serial number
~~~~~~~~~~~~~~~~~~~~~~~~~

The ``uid`` is the serial number of the board's USB serial interface. Connect the
board and list the serial ports with pyserial, which is installed with ottu:

.. code-block:: bash

   python -m serial.tools.list_ports -v

ottu identifies listed boards by this serial number, so a board whose USB
interface has none cannot be used through a device list. An entry may also give
the ``address`` of the port, but then the port must report that same ``uid``,
and the entry only matches while the board is on that port. Leave ``address`` out
to let ottu find the port from the ``uid``.

Features
~~~~~~~~

``features`` is a list of labels describing what a board offers, for example
``gpio`` or ``wifi``. They are free text: ottu only compares them. An entry can
also be a mapping, such as ``{flash: 8MB}``; a requested mapping matches a
feature that has all of its key-value pairs.

Selecting devices with ``--device``
-----------------------------------

``--device`` says which devices a run may use. Without it, any device of the
list may be used. There are two forms.

A bare identifier
   A serial port (``/dev/ttyACM0``, ``/dev/ttyUSB0``, ``COM3``) is taken as an
   address, a hexadecimal string as a UID, and anything else as a name:

   .. tab-set::
      :sync-group: backend

      .. tab-item:: arduino-cli
         :sync: arduino-cli

         .. code-block:: bash

            ottu run --dev-list devices.yaml --device arduino:avr:uno
            ottu run --dev-list devices.yaml --device 7583335393435130E051

Comma-separated ``key=value`` pairs
   The keys are ``name``, ``uid``, ``address`` and ``features``:

   .. tab-set::
      :sync-group: backend

      .. tab-item:: arduino-cli
         :sync: arduino-cli

         .. code-block:: bash

            ottu run --dev-list devices.yaml --device name=infineon:psoc6:cy8ckit_062s2_ai,features=gpio

   All the pairs of one ``--device`` must hold for the same device. To require
   several features, give a JSON list, and quote it for your shell:

   .. code-block:: bash

      ottu run --dev-list devices.yaml --device 'features=["gpio","wifi"]'

Repeat ``--device`` to accept alternatives. A device that satisfies *any* of the
options is acceptable:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --dev-list devices.yaml --device arduino:avr:uno --device features=gpio

Devices must be connected
~~~~~~~~~~~~~~~~~~~~~~~~~

Matching a device in the list is not enough: at run time ottu uses only devices
that are connected, that is, whose serial port is present. Among the matching,
connected devices, ottu takes them in the order of the device list.

Using a device without a list
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you omit ``--dev-list``, ottu uses the devices you describe on the command
line, which then must say what they are. The backend usually needs a name, and
ottu needs an address or a UID to reach the device:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: bash

         ottu run --device name=arduino:avr:uno,address=/dev/ttyACM0

Inspecting devices
------------------

``ottu device query`` prints one value for each device of a list that matches
the filters. It is meant to check your list, and to feed scripts:

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: console

         $ ottu device query name --dev-list devices.yaml
         arduino:avr:uno

         $ ottu device query uid --dev-list devices.yaml --all -f features=gpio
         1106035A012D2400

``KEY`` is one of ``name``, ``uid``, ``address`` and ``features``. By default
only the connected devices are considered; ``--all`` includes the others.
``-f`` takes the same values as ``--device`` and can be repeated for
alternatives. Devices without a value for the key are not printed. Features are
printed as JSON. The path given to ``--dev-list`` is relative to
``--working-dir``.
