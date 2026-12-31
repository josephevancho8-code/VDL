# Getting started with VDL 2.0.0

**Virtual Device Lab · Dovely Solutions Tech**

[Download VDL 2.0.0](https://github.com/josephevancho8-code/VDL/releases/tag/2.0.0) · [Project overview](README.md) · [Official website](https://dovelysolutionstech.com)

This guide takes you from installing VDL to exploring a simulated device and building your first virtual application. No previous VDL experience is required.

## 1. Choose your installer

| Your computer | Download | Status |
| --- | --- | --- |
| Ubuntu / compatible Debian-based Linux | [Linux .deb](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-linux-all.deb) · [Checksum](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-linux-all.deb.sha256) | Tested on Ubuntu 24.04, x86-64 |
| Apple Silicon Mac (M-series) | [macOS .dmg](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-macOS-arm64.dmg) · [Checksums](https://github.com/josephevancho8-code/VDL/releases/download/2.0.0/VDL-2.0.0-macOS.sha256) | Tested on Apple Silicon |
| Intel Mac | No validated installer | Not yet validated |
| Windows | No official native installer yet | Native Windows pre-release planned for V3.1 |

VDL is a simulator for custom virtual OS and application experiences. It does not boot arbitrary desktop operating systems or run arbitrary native applications or APKs.

### Ubuntu / Debian-based Linux

1. Download the .deb and its matching checksum into the same folder.
2. Open a terminal in that folder. If you saved both downloads in your Downloads folder, the following commands apply:

```bash
cd ~/Downloads
sha256sum -c VDL-2.0.0-linux-all.deb.sha256
```

Proceed only if the checksum reports OK. If it fails, download a fresh copy from the official release and verify again.

```bash
sudo apt install ./VDL-2.0.0-linux-all.deb
```

3. Open the applications menu and search for **VDL**, or run:

```bash
vdl
```

Other Linux distributions have not all been validated. A compatible dependency set is required.

### Apple Silicon macOS

1. From Apple menu > About This Mac, verify that your Mac uses an Apple M-series chip.
2. Download the arm64 DMG and macOS checksums into the same folder.
3. Open Terminal in that folder and calculate the disk image checksum:

```bash
cd ~/Downloads
shasum -a 256 VDL-2.0.0-macOS-arm64.dmg
```

Compare the result with the DMG entry in VDL-2.0.0-macOS.sha256. Do not install if they differ.

4. Double-click the DMG. Drag VDL to Applications.
5. Eject the disk image and launch VDL from Applications.

The 2.0.0 Mac package is ad-hoc signed, not Apple-notarized. macOS may restrict opening it. Do not disable system-wide security protections. Obtain the installer only from the official VDL release; if you cannot open it, please report the issue. The native browser's mobile fullscreen and orientation behavior and Studio button contrast in dark mode need refinement.

## 2. Explore your first virtual device

When VDL launches, you are in the simulator, which acts as the host for your virtual device. The demonstration OS is included so you do not need to build one before exploring.

1. Select the device type in the simulator's device controls.
2. Select **START** to boot the virtual device if it is off.
3. Open an app from the virtual home screen. Try Settings, Files, Browser or Music.
4. Use the virtual device's Home control to return to its home screen.
5. Use **PAUSE**, **RESUME** or **STOP** from the simulator as needed.

VDL supports phone, tablet, laptop, workstation, television and game console layouts. Use the simulator's hardware controls to adjust device resources and display settings; these are separate from the guest OS. Available controls and visual layouts vary by device.

| Area | What it does |
| --- | --- |
| Simulator | Starts, pauses and stops the simulated device; manages hardware profiles. |
| Guest OS | Provides the virtual home screen, applications and user interface. |
| OS Manager | Lists, imports, exports and selects independently installed compatible virtual OS environments. |
| Studio | Creates, edits, validates, builds and packages projects. |
| Backup & Recovery | Creates verified backups of managed data and restores recoverable copies without replacing the current workspace. |

The virtual web browser uses the host computer's actual network connection, subject to VDL's simulated network controls. Do not treat it as an isolated security sandbox.

## 3. Open VDL Studio

Select **OPEN STUDIO** in the simulator. Studio is the development workspace; its preview reflects simulator state, but it is not yet a complete interactive mirror.

| Studio area | Purpose |
| --- | --- |
| Recent Projects | Reopen projects you have worked on. |
| Source Explorer | Browse and open project files. |
| Code Editor | Edit supported text and source files. Use SAVE to write edits to disk. |
| Device Preview | View the state of the current simulated device. |
| Build Output / Test Results / Diagnostics | Review build progress, validation results and errors. |
| Build Artifacts | Find generated packages and load compatible apps into the simulator. |
| Terminal | Run controlled development commands. If the embedded input is difficult to use, select OPEN TERMINAL WINDOW. |

## 4. Create your first application project

1. Select **NEW PROJECT**.
2. Enter a project name such as HelloVDL.
3. Choose an application template and language. Python is a convenient starting point; C/C++, Dart and Flutter workflows may require host tools.
4. Choose a parent folder where you own write access. Studio creates a new project folder beneath it.
5. Open the generated entry-point file in Source Explorer. Examine the template before changing it.
6. Save any edits using **SAVE**.
7. Select **BUILD** and review the output. Run **RUN TESTS** if your project has tests.
8. Select **BUILD PACKAGE** to generate a .vdlapp package for a compatible application project.
9. In Build Artifacts, select the application package and **LOAD INTO SIMULATOR**. Confirm installation when prompted. A running compatible virtual OS is required.
10. Return to the virtual device home screen and look for the installed application.

Building an application package does not guarantee that arbitrary host-language code will execute natively within a virtual OS. Follow the project's runtime capabilities and supported guest application format. If a build fails, inspect diagnostics before changing dependencies.

### Useful controlled terminal commands

```text
help
pwd
ls
toolchains
```

Enter these one at a time in VDL's terminal. The controlled terminal is different from your computer's normal Terminal application. It supports selected development operations and approved toolchains, not unrestricted shell access, and does not provide hardened isolation for untrusted code.

## 5. Start creating a virtual OS

VDL ships with an original demonstration OS. Preserve a working copy before experimenting, and use independent OS installations where appropriate.

1. Open a compatible virtual OS project in Studio, rather than an application project.
2. If an editable guest UI is not already present, enter `ui-init` in the VDL terminal.
3. Open `ui.json` and `manifest.json` in Source Explorer. Make one small change at a time and save.
4. Run `ui-check` to validate the UI definition.
5. Increase the guest OS version according to the project's manifest.
6. Use the **OS Updates** menu to build and push an OS update.
7. In the virtual device, open guest Settings to review and install the delivered update. Follow compatibility and recovery prompts.

Development source is separate from installed guest data. Editing a source file does not automatically replace the running OS. Native Settings, Files, Browser and Music interfaces remain runtime-managed in 2.0.0; not every part of the platform can be changed through guest UI definitions yet.

Use OS Manager to select among compatible independent installations. Only import trusted packages.

## 6. Save, move and protect your work

| File type | Purpose |
| --- | --- |
| .vdlapp | Install a compatible virtual application. |
| .vdlproject | Transfer a portable development project. |
| .vdlupdate | Deliver a compatible virtual OS update. |

Use Studio's **Project Transfer** menu to export or import portable projects, check compatibility and manage dependencies. Before transporting a project, save changes, export a copy and verify that the copy can be opened. External projects need separate backups.

Before upgrading VDL, create a verified backup with the simulator's Backup & Recovery manager. Recovery extracts data to a new directory rather than overwriting the current workspace. Do not delete your original source or data until your backup is verified.

## 7. Need help?

- If VDL does not launch, confirm that your installer matches your host operating system and architecture.
- If Studio cannot run a compiler or SDK, use `toolchains` and check the host installation.
- If a package fails validation, check its manifest, required dependencies, target runtime and compatibility.
- If guest UI changes do not appear, make sure you saved and validated the source, built and delivered an update, and installed it from guest Settings.
- If you discover a problem, [open a GitHub issue](https://github.com/josephevancho8-code/VDL/issues) with your VDL version, host OS, device type, steps to reproduce and relevant non-sensitive logs.

## What's next: interactive tutorial

A guided, optional in-app tutorial is planned for V3.1 alongside native Windows pre-release testing. The intended experience will introduce the simulator controls, Studio workspace and first project with step-by-step interactive tasks. Users will be able to skip it or replay it from Studio settings. This is a planned feature, not part of VDL 2.0.0; timing depends on development and testing.

Future demonstration screenshots will be labeled by host platform. Until the macOS Studio interface is refined, screenshots will use Ubuntu Linux.

---

[Download the current release](https://github.com/josephevancho8-code/VDL/releases/latest) · [Full project overview](README.md) · [Official website](https://dovelysolutionstech.com)
