.. rst-class:: home-page

ottu documentation
==================

.. image:: img/ottu-logo-g.png
   :alt: ottu logo
   :width: 200px
   :align: center

Welcome to the **ottu** docs!

**ottu (On-Target Testing Utility)** is a command-line tool, with a Python API,
for automated testing of embedded devices. It builds, flashes and runs your
tests, so you can focus on writing and maintaining them.

**ottu** gives you one workflow from on-target, test-driven development on your
desk to hardware-in-the-loop (HIL) continuous integration in the lab.

**New to ottu?** Start with the :doc:`introduction`, then follow the
:doc:`quickstart`.

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Getting started

   introduction
   installation
   quickstart
   concepts

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: User guide

   user-guide/project-setup
   user-guide/writing-tests
   user-guide/target-libraries
   user-guide/devices
   user-guide/backends
   user-guide/running-tests
   user-guide/test-plans
   user-guide/automation
   troubleshooting

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Reference

   reference/cli
   reference/project-file
   reference/device-list
   reference/backend-file
   reference/test-plan
   reference/output

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Extending ottu

   architecture
   custom-integration

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Project

   contributing
   dev-setup
   conventions
   ci
