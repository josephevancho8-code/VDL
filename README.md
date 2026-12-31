# VDL — Virtual Device Lab

**Version 2.0.0 · The Portable Computing Platform**

Developed by **Dovely Solutions Tech**. Innovation without limitations.

[Official website](https://dovelysolutionstech.com) · [Download VDL 2.0.0](https://github.com/josephevancho8-code/VDL/releases/tag/2.0.0) · [Getting Started](GETTING_STARTED.md) · [Release Documentation](https://github.com/josephevancho8-code/VDL/blob/2.0.0/README.md) · [Roadmap](https://github.com/josephevancho8-code/VDL/blob/2.0.0/ROADMAP.md) · [Report an issue](https://github.com/josephevancho8-code/VDL/issues)

VDL is a lightweight virtual device simulator and integrated development environment for building, testing and sharing virtual operating systems and applications. It is designed for game developers, modders, students, independent creators and hobbyists who want to experiment with virtual device experiences without requiring expensive hardware.

## Download VDL 2.0.0

Released **December 31, 2026**. Free to use under the [VDL license](https://github.com/josephevancho8-code/VDL/blob/2.0.0/LICENSE).

| Platform | Download | Tested on |
| --- | --- | --- |
| Linux (Ubuntu / compatible Debian-based distributions) | [Linux installer (.deb)](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-linux-all.deb) · [SHA-256 checksum](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-linux-all.deb.sha256) | Ubuntu 24.04, x86-64 |
| macOS (Apple Silicon) | [Mac installer (.dmg)](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-macOS-arm64.dmg) · [SHA-256 checksums](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-macOS.sha256) | MacBook Air M1 |
| Intel Mac | Not yet validated | — |
| Windows | Planned; no official installer yet | — |

See the [full release notes and distribution assets](https://github.com/josephevancho8-code/VDL/releases/tag/2.0.0), including macOS third-party notices and upstream source archives.

> The default branch provides this project overview. For the released V2.0.0 code, use the [2.0.0 tag](https://github.com/josephevancho8-code/VDL/tree/2.0.0), rather than the older V1 code on the default branch or a moving development branch.

## VDL 2.0.0 in action

| Phone simulator | Television layout |
| --- | --- |
| ![VDL phone simulator running a custom guest OS](assets/vdl-2.0.0-ubuntu-phone-simulator.webp) | ![VDL television layout running a custom guest OS](assets/vdl-2.0.0-ubuntu-television.webp) |
| Simulated phone with a configurable virtual device. | The same guest OS displayed on a television form factor. |

| VDL Studio | Controlled terminal |
| --- | --- |
| ![VDL Studio editing a virtual OS UI definition](assets/vdl-2.0.0-ubuntu-studio.webp) | ![VDL controlled terminal showing available commands](assets/vdl-2.0.0-ubuntu-terminal.webp) |
| Source editing, device preview, project transfer and OS update tools. | Built-in development commands and toolchain discovery. |

**Virtual OS Manager** — manage separately installed virtual operating systems, import/export packages and select an OS.

![VDL Virtual OS Manager showing independent OS installations](assets/vdl-2.0.0-ubuntu-os-manager.webp)

*Captured on Ubuntu Linux — VDL 2.0.0. The Sandbox OS shown is a separately installed example guest, not the VDL application version.*



## What you can build

- Original virtual operating systems, custom home screens and application interfaces.
- Simulated phones, tablets, laptops, workstations, televisions and game consoles.
- Portable projects and apps for experimenting with in-game device experiences.
- Device-specific prototypes with configurable display, memory, CPU and storage profiles.

VDL is a virtual simulation runtime, **not a general-purpose virtual machine or a native Android/iOS/Linux application emulator**. Game-engine integration and broader application compatibility are future development goals.

## What's new in V2.0.0

| Area | Capabilities |
| --- | --- |
| Virtual OS library | Independent installations, OS selection, import/export and reversible archiving |
| Guest OS updates | Compatibility checks, staged installation, recovery and rollback |
| Editable interfaces | Guest UI definitions, custom application screens and navigation |
| Portable projects | Runtime capability checks, managed dependencies and offline package storage |
| Simulator | Six device types, hardware controls, portrait/landscape layouts where applicable, virtual network controls |
| Media | Integrated web browser, browser video playback and local audio playback |
| Data protection | Verified backups, SHA-256 integrity checks and non-destructive recovery |
| Host platforms | Native Linux GTK/WebKit and Apple Silicon macOS Qt frontends |

The V2.0.0 release reports 273 passing automated regression tests across Linux and macOS build environments. The Linux upgrade from V2 RC1 was also tested for preservation of managed user data and configuration.

## VDL Studio

Studio combines a project explorer, source editor, device preview, build and test tools, diagnostics, controlled terminal, package builder, dependency tools and OS update delivery.

Available project templates and host toolchains include Python, C, C++, Dart and Flutter. Install the necessary host compilers or SDKs for the workflows you use.

| Package | Purpose |
| --- | --- |
| .vdlapp | Virtual application package |
| .vdlproject | Portable development project |
| .vdlupdate | Virtual operating system update |

### Create and update a virtual OS

1. Open the original demonstration OS or an independently imported compatible OS project in Studio.
2. Use `ui-init` to initialize a guest UI definition if needed.
3. Edit `ui.json` and `manifest.json` in the source editor.
4. Save your changes and run `ui-check` in the controlled terminal.
5. Increase the OS version, build an update from **OS Updates**, and deliver it to your simulated device.
6. Install the update through guest Settings.

Installed guest data and development source are separate. Native Settings, Files, Browser and Music interfaces remain runtime-managed in V2.0.0; broader guest UI customization is planned.

## Installation

### Linux

Download the installer and its matching checksum into the same folder. From that folder, run:

```bash
sha256sum -c VDL-2.0.0-linux-all.deb.sha256
sudo apt install ./VDL-2.0.0-linux-all.deb
```

Launch **VDL** from your applications menu or run `vdl`.

The package was validated on Ubuntu 24.04. Other distributions may require compatible dependencies; broader Linux packaging is planned.

### macOS

1. Download the Apple Silicon DMG and matching checksum file.
2. Run `shasum -a 256 VDL-2.0.0-macOS-arm64.dmg` and compare the result against the DMG entry in the supplied checksum file.
3. Open the disk image and drag VDL into Applications.

The application is ad-hoc signed, not Apple-notarized, so macOS may require approval to open it. Third-party notices and source archives accompany the release. Independent license-compliance certification and rebuilding with modified Qt libraries have not been completed.

### Source code and development

To obtain the exact released source:

```bash
git clone --branch 2.0.0 --single-branch https://github.com/josephevancho8-code/VDL.git VDL
cd VDL
```

Follow the [tagged development and source installation instructions](https://github.com/josephevancho8-code/VDL/blob/2.0.0/README.md) for your platform. Those instructions were prepared before the final macOS DMG was distributed; the installer is now available above.

## Upgrade and recovery

Before installing a platform upgrade, save your work and create a verified backup with the VDL Backup Manager. External projects need separate backups. Recovery extracts backed-up data into a new directory rather than replacing the existing workspace.

## Known limitations

- Browser fullscreen and rotation on mobile device layouts need further refinement on macOS.
- Changing the device type or orientation on macOS may require refreshing the webpage.
- Studio's device preview is not yet a complete live interactive mirror.
- The controlled development terminal is not a hardened isolation boundary for untrusted code.
- Arbitrary operating systems and native applications cannot automatically be imported as VDL-compatible packages.

Only import projects and packages from trusted sources.

## Roadmap

| Milestone | Planned direction |
| --- | --- |
| V2.0.x | Maintenance, installer reliability, security and data protection |
| V2.1 | Modern virtual OS experience, browser improvements, widgets, lock screens, wallpapers and additional apps |
| V2.2 | Virtual App Store, Game Center and expanded application ecosystem |
| V2.3–V2.5 | Studio improvements, game-engine integration, device exports, host compatibility and reliability |
| V3 and later | Expanded creator ecosystem, native Windows testing, device design and native export research |
| V4 | Extended application compatibility research and optional platform plugins |

These are development goals, not features shipped in V2.0.0. Windows availability, compatibility research and release schedules depend on testing and may change.

Read the [published roadmap](https://github.com/josephevancho8-code/VDL/blob/2.0.0/ROADMAP.md) for the original release plan and the [changelog](https://github.com/josephevancho8-code/VDL/blob/2.0.0/CHANGELOG.md) for development history. The [final release notes](https://github.com/josephevancho8-code/VDL/releases/tag/2.0.0) reflect final installer availability.

## Licensing and creator ownership

VDL is proprietary, free-to-use software with publicly available source under the [VDL license](https://github.com/josephevancho8-code/VDL/blob/2.0.0/LICENSE). VDL itself may not be resold or redistributed in modified form without permission. Third-party components retain their respective licenses.

Creators retain ownership of their original applications, virtual operating systems, projects, designs and assets made using VDL, subject to applicable third-party rights and licenses.

## Feedback and community

Found a bug or have a feature idea? [Open a GitHub issue](https://github.com/josephevancho8-code/VDL/issues).

Please include your host operating system, VDL version, simulated device type, steps to reproduce and relevant logs. Feedback from independent creators and game modders is welcome.

- [Official website](https://dovelysolutionstech.com)
- [Latest release](https://github.com/josephevancho8-code/VDL/releases/latest)
- [VDL 2.0.0 source](https://github.com/josephevancho8-code/VDL/tree/2.0.0)
- [Original V1 README](https://github.com/josephevancho8-code/VDL/blob/7aceecd8a7569f33b1f1666c39ec580402e9b194/README.md)

---

**Dovely Solutions Tech — Virtual Device Lab**  
Building accessible development tools for independent creators.
