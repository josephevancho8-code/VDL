# VDL — Virtual Device Lab

## Version 2.0.0

Developed by Dovely Solutions.

VDL is a virtual device simulation and software development platform designed
to give creators an affordable environment in which to build, test, share
and experiment with virtual operating systems and applications.

Our long-term vision is a portable computing platform for game developers,
students, independent creators and hobbyists.

## What's new in V2

- Portable runtime capability contract
- Cross-platform dependency management
- Offline dependency repository
- Portable project import and export
- Independent virtual operating system installations
- Virtual OS library and OS Manager
- Virtual OS update packages
- Update compatibility validation
- Installation recovery and rollback
- Integrated graphical web browser
- Music playback and volume controls
- Virtual network settings
- Simulator-level hardware controls
- Device-specific layouts and navigation
- Improved Studio development workflow
- Native macOS Apple Silicon support
- Native Linux GTK and WebKit integration

## Supported virtual devices

- Smartphone
- Tablet
- Laptop
- Workstation
- Television
- Game console

VDL separates simulated hardware controls from the guest operating system.
Users can change device configurations without relying on an imported OS
to provide its own hardware settings.

## VDL Studio

VDL Studio provides an integrated development environment with:

- Source code editor
- Project management
- Recent projects
- Source Explorer
- Controlled development terminal
- Build and test commands
- Diagnostics
- Build artifact management
- Application packaging
- OS update creation and delivery
- Portable project transfer
- Runtime compatibility checks
- Dependency management

Python, C, C++, Dart and Flutter development workflows are supported through
project templates and available toolchains. Additional toolchains may require
installation on the host.

## Portable project architecture

VDL aims to make projects transferable between supported host platforms.

Applications and guest operating systems use VDL runtime capabilities rather
than assuming that every computer has identical native dependencies.

Package formats include:

| Format | Purpose |
|---|---|
| .vdlapp | Virtual application package |
| .vdlproject | Portable development project |
| .vdlupdate | Virtual operating system update |

A compatible project can be checked against the runtime contract before use.

## Virtual operating systems

VDL includes its original demonstration operating system.

The OS Manager allows users to manage independently installed operating
systems, import compatible projects, export systems and select their active OS.

Operating system source code is separated from installed OS data.

Developers can create an update in Studio, deliver it to a virtual device
and install the update from the guest OS rather than automatically
replacing the running system whenever source code changes.

## Media and networking

The virtual browser connects to real websites through the host network,
subject to VDL's simulated network controls.

The Music app supports playback of compatible user-provided audio files.

Linux uses GTK, WebKitGTK and GStreamer. macOS uses Qt WebEngine and
native Apple audio technology.

## Installing VDL

Download the Linux installer or follow the macOS source installation instructions.

### Linux — Debian and Ubuntu

Install the provided Debian package:

    sudo apt install ./VDL-2.0.0-linux-all.deb

Launch VDL from your application menu or run:

    vdl

Tested on Ubuntu 24.04 on an x86-64 computer.

The native Linux implementation supports video fullscreen and rotation
across all six simulated device types.

Additional Linux distributions will be validated in future releases.

### macOS — Apple Silicon

VDL is currently available as a source installation for macOS.
The standalone DMG is pending packaging and third-party license review.

With Homebrew installed, run:

    brew install python@3.12 python-tk@3.12
    git clone --branch v2-development https://github.com/josephevancho8-code/VDL.git
    cd VDL
    "$(brew --prefix python@3.12)/bin/python3.12" -m venv .venv
    .venv/bin/python -m pip install -r packaging/requirements-macos-build.txt
    .venv/bin/python -m vdl.main --qt

Tested from source on Apple Silicon.

Browser fullscreen and orientation changes remain known limitations.
Intel Mac compatibility has not yet been tested.

### Windows

Windows support is planned for V2.5.

## Current limitations

VDL is still under active development.

- Mobile video fullscreen, orientation changes and browser resizing need
  additional refinement on macOS.
- Changing device layout may require reloading a webpage on macOS.
- Cross-distribution Linux packaging is planned but not yet validated.
- Studio's device preview is not yet a complete live interactive mirror.
- Arbitrary third-party operating systems cannot automatically be converted
  into VDL-compatible systems.
- VDL is a simulation runtime, not a general-purpose virtual machine.
- The controlled terminal is not a hardened security sandbox for untrusted code.

Only import projects and packages from trusted sources.

## Development and testing

From a compatible development environment:

    python3 -m unittest discover -s tests -q

The installed Linux V2.0 candidate passed its regression suite.

See CHANGELOG.md for the release history and ROADMAP.md for planned
development through V4.

## License and ownership

See LICENSE for the terms governing VDL.

Third-party components retain their respective licenses.

VDL is intended to provide creators with an accessible development platform.
Content that users create remains subject to their own rights and licenses.

## Contributing and feedback

Please report reproducible issues through GitHub Issues.

Include your operating system, VDL version, device type and relevant logs.

VDL welcomes practical feedback from developers, creators, students
and people interested in virtual device development.

---

VDL is being developed to give creators an opportunity to build,
experiment, learn and share without requiring expensive development setups.


## Editable virtual OS interfaces

Open a virtual OS project in Studio.

Use the VDL Terminal:

    ui-init
    ui-check

Edit ui.json and manifest.json using the Source Explorer.
Save your changes, validate the UI, increase the OS version,
and build an update through the OS Updates menu.

Install the update through guest Settings.

Native Settings, Files, Browser and Music interfaces remain
runtime-managed in this version.

## Backup and recovery

Before upgrading VDL, save your work and create a verified
backup through the simulator Backup Manager.

Recovery extracts data into a new directory.

External projects require separate backups.

The Linux upgrade from RC1 to V2.0 was successfully tested
without changes to managed user data or Studio configuration.
