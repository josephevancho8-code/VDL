# VDL Changelog

## V2.0.0 — Portable computing platform

- Editable guest OS interfaces and custom application screens.
- New ui-init and ui-check terminal commands.
- Guest UI validation and responsive layouts.
- Verified user backups and non-destructive recovery.
- Successful Ubuntu upgrade data preservation test.
- Installed Linux V2.0 regression testing.
- macOS source support.
- macOS installer pending final distribution review.


## V2.0.0 RC1 — Initial cross-platform release candidate

### Portable computing foundation

- Added versioned runtime capability contracts.
- Added project compatibility validation.
- Added managed dependency registries.
- Added offline package storage and integrity verification.
- Added platform and architecture-aware package resolution.
- Added portable project transfer.

### Virtual operating systems

- Separated development source from installed guest OS files.
- Added independent OS installations and storage.
- Added an OS library and OS Manager.
- Added OS import, export, selection and reversible archiving.
- Added OS update package creation, delivery and discovery.
- Added device-specific update compatibility.
- Added staged installation, recovery and rollback.
- Integrated independent OS projects with Studio.

### Simulator

- Moved simulated hardware settings outside the guest operating system.
- Added device-specific volume and rotation controls.
- Added portrait and landscape support.
- Improved application icons and form-factor layouts.
- Added virtual Wi-Fi and airplane-mode controls.
- Added guest quick controls and media controls.

### Browser and music

- Added integrated graphical browsing.
- Added embedded video playback.
- Added browser fullscreen controls.
- Added local audio playback, pause, resume, seeking, volume and mute.
- Added native Linux media integration.
- Added native macOS audio integration in the separately built Mac candidate.

### Studio

- Added portable project import and export.
- Added compatibility checking.
- Added dependency management.
- Added OS update build and push workflows.
- Improved source workspace management.

### Platform support

- Tested native Linux implementation on Ubuntu.
- Added native Qt frontend for Apple Silicon macOS.
- Built a Linux Debian installer.
- Built a macOS DMG installer.
- Verified the Mac application signature after browser operation.
- Verified the Mac disk image checksum.

### Known issues

- Mobile fullscreen and responsive browser rotation need refinement on Mac.
- Mac browser rendering can require a refresh after device changes.
- Mac release candidate is not Apple-notarized.
- Linux distribution-independent installation requires further work.
- Exact source and packaging changes used for the Mac build still need to be
  consolidated into the shared release branch.
- Bundled test-runner and third-party distribution checks remain outstanding.

### Testing

254 automated regression tests passed at the development checkpoint.
Installed applications have additionally undergone manual testing.

## V1.0.0 — Initial release

- Initial virtual device simulator
- Device lifecycle and profiles
- Virtual storage and filesystem
- Original demonstration OS
- VDL Studio
- Project templates and development terminal
- Virtual application packages
- Initial Ubuntu installer

V1 remains preserved in the repository history and release archive.
