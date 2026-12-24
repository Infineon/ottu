Installation
============

Requirements
------------

- **Operating system**: ottu is primarily tested on Unix-like systems such as Linux and macOS. Some features might not be supported on Windows.
- **Python** 3.11 or newer (`download <https://www.python.org/downloads/>`_).
  ottu is tested with Python 3.11 to 3.15.
- A **serial interface** on the target devices, typically serial-over-USB.

Backend
~~~~~~~

Make sure your backend toolchain is installed and made available in your system's ``PATH``.

.. tab-set::
   :sync-group: backend

   .. tab-item:: arduino-cli
      :sync: arduino-cli

      * `arduino-cli <https://arduino.github.io/arduino-cli/>`_ 
      * Arduino core for your target board
      * `arduino-ottu-target <https://github.com/Infineon/arduino-ottu-target>`_ library

For details about the built-in and custom backends, see :doc:`user-guide/backends`.


Install from PyPI
-----------------

.. code-block:: bash

   pip install ottu

Installing into a virtual environment, or with a tool such as ``pipx`` or
``uv tool``, keeps ottu separate from your other Python packages:

.. code-block:: bash

   pipx install ottu
   # or
   uv tool install ottu

Install from source
-------------------

.. code-block:: bash

   git clone https://github.com/Infineon/ottu.git
   cd ottu
   pip install .

To set up a development environment, see :doc:`/dev-setup`.

Verify the installation
-----------------------

.. code-block:: bash

   ottu --version
   ottu --help

The second command lists the available commands, ``run`` and ``device``.

Upgrade and uninstall
---------------------

.. code-block:: bash

   pip install --upgrade ottu
   pip uninstall ottu

Next, follow the :doc:`quickstart`.
