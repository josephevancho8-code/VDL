# VDL Development Roadmap

VDL is a portable virtual computing and development platform
for creators, students, hobbyists and game developers.

Features and version schedules may change based on testing
and community feedback.

## V2.0 — Portable Computing Foundation

- Linux and Apple Silicon macOS support
- Portable runtime and dependency management
- Independent virtual operating systems
- Virtual OS installation, updates and rollback
- Integrated browser and music playback
- Simulator-owned hardware controls
- Editable guest OS interfaces through Studio
- Verified user data backup and recovery
- Non-destructive platform upgrades

## V2.0.x — Stability and Maintenance

- Bug fixes and security updates
- Installer improvements
- Backup and recovery safeguards
- Cross-platform compatibility testing
- Performance optimization
- Improved documentation

## V2.1 — Modern Virtual Devices

- macOS browser fullscreen and rotation fixes
- Browser home page, history and clear-history controls
- Browser settings and zoom controls
- Modern, lightweight virtual device designs
- Fullscreen virtual device display
- Interactive guest operating system settings
- Lock screens and widgets
- Wallpapers and personalization
- Gallery, Notes and Weather applications
- Video media player
- Application organization and drag-to-reorder
- Long-press application controls
- Improved touch navigation and multitasking

## V2.2 — Virtual OS and Application Ecosystem

- Expand the built-in VDL operating system beyond its demo
- Virtual application store
- Game Center and My Apps
- Virtual application installation and removal
- Original demonstration games
- Application permissions and runtime capabilities
- Additional virtual OS templates
- OS integration and adapter interfaces
- Guest application development through Studio and VDL Terminal

## V2.3 — Studio Expansion

- Git and GitHub integration
- Repository management
- Interactive development tutorials
- Expanded controlled terminal commands
- Improved source editing

Fantastic! **VDL V2.0 has now successfully upgraded from RC1 without losing your managed user data.**

That's a milestone worth documenting.

## Step 183 — Update the README, changelog and roadmap

Run in Ubuntu:

```bash
cd ~/VDL || exit 1

python3 - <<'PY'
from pathlib import Path

p = Path("README.md")
text = p.read_text()

text = text.replace(
    "## Version 2.0.0 Release Candidate 1",
    "## Version 2.0.0"
)

text = text.replace(
    "- Portable runtime capability contract",
    "- Editable virtual OS interfaces through Studio\n"
    "- Verified user data backups and recovery\n"
    "- Portable runtime capability contract",
    1
)

text = text.replace(
    "VDL-2.0.0-rc1-linux-all.deb",
    "VDL-2.0.0-linux-all.deb"
)

text = text.replace(
    "## Media and networking",
    """## Creating your own virtual OS interface

Open your virtual OS source project in VDL Studio.

In the VDL Terminal, enter:

    ui-init
    ui-check

Open ui.json in the Source Explorer and edit its home screen
colors, title, subtitle, app layout and custom application screens.

Applications must be declared in manifest.json.

Save your changes and run ui-check again. Increase the OS version
in manifest.json, then build an OS update using the OS Updates menu.
Install the compatible update through the guest Settings application.

Existing systems without ui.json retain their original interface.
The built-in native Settings, Files, Browser and Music interfaces
cannot yet be replaced through this schema.

## Backups and upgrading

Before updating VDL itself:

1. Save your work and stop the simulator.
2. Open the simulator Backup Manager.
3. Create and verify a backup.
4. Close VDL before installing the new version.

Backups include managed user data and applicable Studio configuration.
Projects stored outside VDL's managed directories require separate backups.

Recovery extracts verified data into a new directory rather than
overwriting your live workspace.

An Ubuntu upgrade from V2 RC1 to V2.0 was tested successfully,
with managed user data and configuration preserved.

## Media and networking"""
)

text = text.replace(
    "The development milestone reached 254 passing regression tests.",
    "Regression tests cover the portable runtime, OS updates, "
    "guest UI definitions,\nbackup recovery and other core components. "
    "The installed Linux V2.0 candidate\npassed its regression suite."
)

text = text.replace(
    "development through V3.",
    "development through V4."
)

p.write_text(text)

p = Path("CHANGELOG.md")
text = p.read_text()

text = text.replace(
    "# VDL Changelog\n",
    """# VDL Changelog

## V2.0.0 — Portable computing platform

### Creator functionality

- Editable guest OS interfaces using ui.json.
- Custom application screens and navigation.
- Responsive home screen layouts.
- Guest UI validation before OS update installation.
- New ui-init and ui-check Studio terminal commands.
- Compatibility with existing virtual OS projects.

### Data protection

- Verified user data backups.
- SHA-256 integrity verification.
- Non-destructive backup recovery.
- Simulator Backup Manager.
- Successful Linux upgrade preservation test.
- Regression testing of the installed Linux candidate.

### Distribution

- Linux V2.0 Debian package.
- macOS source installation support.
- Standalone macOS installer pending final distribution review.
- Windows support remains planned.

"""
)

p.write_text(text)

print("PASS: README and changelog updated")
PY
cat > ROADMAP.md <<'EOF'
# VDL Development Roadmap

Features and versions may change with testing and community feedback.

## V2.0 — Portable computing foundation

- Portable runtime and dependency management
- Independent virtual operating systems
- OS updates, recovery and rollback
- Editable guest OS interfaces
- Studio development environment
- Verified backups
- Linux and Apple Silicon macOS support

## V2.0.x — Stability patches

- Installer reliability
- Security improvements
- Bug fixes
- Data protection
- Cross-platform consistency

## V2.1 — Modern virtual device experience

- macOS browser fullscreen and rotation fixes
- Browser home page, history, clear history and settings
- Browser zoom controls
- Modern lightweight virtual OS interface
- Improved device frames and full-screen simulation
- Lock screen and widgets
- Custom wallpapers
- Gallery, Notes, Weather and Video Player applications
- Expanded guest settings
- Improved touch gestures and recent applications
- Guest UI development through VDL Studio

## V2.2 — Virtual application ecosystem

- Virtual application store
- Game Center and My Apps
- Sample games and applications
- Application installation and uninstallation
- Hold-to-edit and drag-to-reorder applications
- OS-specific application compatibility
- Expanded runtime APIs
- Additional virtual OS templates

## V2.3 — Studio expansion

- Built-in tutorials
- Git and GitHub integration
- Repository management
- Improved interactive simulator preview
- More controlled terminal commands
- Managed offline development toolchains
- Improved diagnostics and project templates
- Workspace and editor improvements

## V2.4 — Game development integration

- Virtual devices embedded in games
- Game-engine adapters and runtime exports
- Blender asset integration research
- Virtual kiosks and electronic billboards
- Device input and event APIs
- Interactive in-game software updates

## V2.5 — Expanded platform support

- Native Windows support and testing
- Broader Linux distribution support
- Additional macOS compatibility testing
- Cross-platform installer improvements

## V2.5.x — Security and performance

- Stronger workload isolation
- Dependency authenticity verification
- Improved backup and recovery safeguards
- Update integrity
- Lightweight runtime optimization

## V3 — Portable creator ecosystem

- Mobile VDL companion application
- Import and run compatible virtual OS packages
- Portable virtual applications and games
- Smartwatch, smart glasses and additional device categories
- Advanced virtual device designer
- Extended game-engine integration
- Native application export and compiler research

## V4 — Extended compatibility research

- Android APK compatibility
- Linux application compatibility
- Optional runtime compatibility plugins
- Investigation of Apple application compatibility
- Target-specific native build environments
- Additional paths from simulation to real deployment

Compatibility will depend on supported architectures, APIs,
SDKs, licensing and platform restrictions.

## Development principle

Guest operating systems and applications should be developed
inside VDL Studio whenever supported.

VDL's underlying runtime and platform are developed separately.

Creators retain ownership of their original creations.
Projects should remain portable and user data protected.
