Device list
===========

A device list describes the boards ottu may use. It is a YAML file, given to
``ottu run`` and ``ottu device query`` with ``--dev-list``. See
:ref:`concepts-device`.

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      .. code-block:: yaml

         version: 1
         devices:
           - name: infineon:psoc6:cy8ckit_062s2_ai
             uid: 191C0C5A012D2400
             features:
               - gpio
           - name: arduino:avr:uno
             uid: 7583335393435130E051
             address: /dev/ttyACM0

Top level
---------

Unknown keys are rejected, and values must have the exact type given.

``version``
   Schema version. Must be the integer ``1``.

``devices``
   List of device entries. Required.

Device entry
------------

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Key
     - Type
     - Description
   * - ``name``
     - string, required
     - Name of the device, as the backend expects it. It is available to the
       backend as ``{name}`` and ``{device}``.
   * - ``uid``
     - string, required
     - Serial number of the USB serial interface. Hexadecimal digits. It must be
       unique in the list: two entries with the same ``uid`` are rejected.
   * - ``address``
     - string, optional
     - Serial port: ``/dev/ttyACM*``, ``/dev/ttyUSB*`` or ``COM*``. Any other
       value is rejected. When given,
       the port must report the same ``uid``. When omitted, the port is found
       from the ``uid``.
   * - ``features``
     - list, optional
     - Labels describing the device. Each item is a string, a number, a boolean,
       ``null`` or a mapping.

A device is *connected* when a serial port with the matching UID (and address, if
given) is present. The serial connection is opened at 115200 baud.
