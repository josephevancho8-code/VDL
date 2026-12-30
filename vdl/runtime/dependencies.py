"""Internal dependency compatibility management for VDL."""


def check_dependencies(required, installed):
    errors = []

    if not isinstance(required, dict):
        return {
            "compatible": False,
            "errors": ["Invalid dependency requirements."],
        }

    for name, version in required.items():
        if not isinstance(name, str) or not name.strip():
            errors.append("Invalid dependency name.")
        elif not isinstance(version, str) or not version.strip():
            errors.append(f"Invalid version for {name}")
        elif name not in installed:
            errors.append(f"Missing dependency: {name}")
        elif installed[name] != version:
            errors.append(
                f"Version mismatch: {name} requires {version}, "
                f"installed {installed[name]}"
            )

    return {
        "compatible": not errors,
        "errors": errors,
    }
