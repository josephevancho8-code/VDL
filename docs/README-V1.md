# VDL — Virtual Device Lab

VDL (Virtual Device Lab) is a virtual operating-system and device development environment created by Dovely Solutions.

It provides a workspace for creating, running, and testing virtual operating systems and applications across different device form factors.

VDL aims to make virtual device development accessible without requiring expensive hardware.

## Features

### VDL Studio

- Project creation and management.
- Source file explorer and code editor.
- Build and package management.
- Test execution and diagnostics.
- Integrated controlled terminal.
- Virtual device preview workspace.

### Virtual Devices

VDL V1 supports six device profiles:

- Phone
- Tablet
- Laptop
- Workstation
- Television
- Console

Each device profile can define screen dimensions, memory, CPU cores, and storage capacity.

### Virtual Operating System

The included demo OS provides built-in applications and a starting point for developing virtual operating systems.

The initial demo includes:

- Settings
- Files
- Browser
- Music

### Development Toolchains

VDL Studio can detect and use supported development tools installed on the host computer.

Supported toolchains include:

- Python
- C
- C++
- Dart
- Flutter

Toolchains and SDKs must be installed separately.

### Controlled Terminal

VDL includes an integrated terminal with an approved command interface.

Terminal navigation and file operations are restricted to the VDL repository. Approved development tools can be launched through the integrated execution system.

Approved host tools execute with the operating-system permissions of the user running VDL. The controlled terminal is not a complete operating-system security sandbox.

## Requirements

- Linux desktop environment
- Python 3.12 or newer
- Tkinter
- Git

Optional development tools:

- GCC / G++
- Dart SDK
- Flutter SDK

## Installation

Clone the repository:

    git clone YOUR_VDL_REPOSITORY_URL
    cd VDL

Create a Python virtual environment:

    python3 -m venv .venv

Install Tkinter if necessary. On Ubuntu:

    sudo apt install python3-tk

Launch VDL:

    ./launch-vdl.sh

## Running Tests

Run the automated test suite:

    .venv/bin/python -m unittest discover -s tests -v

## Example Projects

The workspace contains example projects demonstrating different development environments and languages.

- workspace/os — Demo virtual operating system.
- workspace/bus — Python application example.
- workspace/plane — Flutter/Dart project example.
- workspace/ship — Dart application example.
- workspace/valet — C++ project example.

## Project Structure

    VDL/
    ├── assets/
    ├── tests/
    ├── vdl/
    │   ├── core/
    │   ├── devices/
    │   ├── display/
    │   ├── monitor/
    │   ├── runtime/
    │   ├── storage/
    │   └── studio/
    ├── workspace/
    │   ├── os/
    │   ├── bus/
    │   ├── plane/
    │   ├── ship/
    │   └── valet/
    ├── launch-vdl.sh
    └── README.md

## Development Status

VDL V1 is an early public development release.

It provides a working foundation for virtual device simulation, operating-system development, and application testing.

Future versions may expand operating-system compatibility, device simulation, development workflows, and platform integrations.

## Ownership and Licensing

VDL Studio, the VDL Simulator, and the underlying VDL platform are products of Dovely Solutions.

VDL is distributed under a custom license. The VDL platform may not be resold as a standalone product without permission from Dovely Solutions.

Applications, virtual operating systems, projects, and other original creations made by users with VDL remain the sole property of their respective creators.

Dovely Solutions does not claim ownership of original user-created content merely because it was developed using VDL.

Users are responsible for respecting the licenses and rights of third-party libraries, assets, SDKs, and other components incorporated into their creations.

The complete licensing terms are provided in the repository's LICENSE file.

VDL may be downloaded, used, and shared in unmodified form free of charge under that license. VDL itself may not be resold or redistributed as a paid product without written permission from Dovely Solutions.

Creators retain ownership of their original applications, virtual operating systems, projects, and assets made using VDL. They may independently distribute or sell those creations, subject to applicable third-party licenses.

## Future Distribution

Dovely Solutions intends to provide packaged VDL application downloads so users can install and launch VDL Studio and the Simulator without manually configuring a development environment or using terminal commands.

The GitHub source release provides the initial developer distribution.
