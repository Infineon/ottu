[![Tests](https://github.com/Infineon/ottu/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Infineon/ottu/actions/workflows/tests.yml)
[![Lint](https://github.com/Infineon/ottu/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/Infineon/ottu/actions/workflows/lint.yml)
[![Format check](https://github.com/Infineon/ottu/actions/workflows/format-check.yml/badge.svg?branch=main)](https://github.com/Infineon/ottu/actions/workflows/format-check.yml)
[![Codespell](https://github.com/Infineon/ottu/actions/workflows/codespell.yml/badge.svg?branch=main)](https://github.com/Infineon/ottu/actions/workflows/codespell.yml)
[![Build docs](https://github.com/Infineon/ottu/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/Infineon/ottu/actions/workflows/docs.yml)

# ottu

<p align="center">
  <img src="https://raw.githubusercontent.com/Infineon/ottu/main/docs/img/ottu-logo-g.png" alt="ottu logo" width="200">
</p>

**ottu (On-Target Testing Utility)** is a command-line tool, with a Python API,
for automated testing of embedded devices. It builds, flashes and runs your
tests, so you can focus on writing and maintaining them.

**ottu** gives you one workflow from on-target, test-driven development on your
desk to hardware-in-the-loop (HIL) continuous integration in the lab.

> [!WARNING]
> ottu is in alpha and under active development. Commands, options and file
> formats may change without notice, so it is not yet ready for production use.

## Documentation

The documentation is hosted on Read the Docs: https://ottu.readthedocs.io/en/latest/

## Backends

A backend defines how a test is built and programmed onto a device.

The following backends are currently supported:
 
- [`arduino-cli`](https://arduino.github.io/arduino-cli/)

See the [backends guide](https://ottu.readthedocs.io/en/latest/user-guide/backends.html)
for more details.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](https://github.com/Infineon/ottu/blob/main/CONTRIBUTING.md)
for how to get started.

## License

ottu is distributed under the [MIT License](https://github.com/Infineon/ottu/blob/main/LICENSE).

