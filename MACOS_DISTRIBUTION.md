# VDL macOS Distribution Review

## VDL ownership

VDL Studio, the simulator, original platform code and branding
remain the property of Dovely Solutions.

Original user-created content belongs to its creators.

Third-party components remain subject to their respective
licenses. VDL's proprietary terms do not override those rights.

## Upstream source materials

The previous macOS build reported:

| Component | Version |
|---|---|
| Qt | 6.12.1 |
| PySide6 | 6.12.1 |
| Qt WebEngine | 6.140.0 |
| Chromium | 140.0.7339.264 |

The official upstream source archives and their license materials
have been identified and collected for review.

The final binary inventory must be checked against these sources.

## Third-party rights

Where required by applicable third-party licenses, recipients
retain their rights to modify, replace, relink and redistribute
the covered third-party components.

Nothing in VDL's proprietary license restricts reverse engineering
to the extent necessary for exercising applicable third-party
license rights and debugging modifications to covered libraries.

These rights do not transfer ownership of VDL's original code.

## Distribution checklist

- Verify application and installer signatures.
- Review the actual bundled framework and library inventory.
- Remove unnecessary optional dependencies.
- Include applicable third-party license and copyright notices.
- Provide access to complete corresponding source where required.
- Document library replacement and rebuilding procedures.
- Verify the packaged application's functionality on macOS.
- Clearly disclose signing and notarization status.

## Current status

Upstream license materials have been collected.

The final standalone installer remains pending review.
This document is not a certification of license compliance.

The macOS source installation remains separately available.
