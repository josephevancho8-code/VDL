"""Validate project requirements against the VDL runtime."""

from vdl.runtime.contract import (
    RUNTIME_ID,
    CONTRACT_VERSION,
    missing_capabilities,
)


def check_compatibility(requirements):
    errors = []

    if requirements.get("runtime_id") != RUNTIME_ID:
        errors.append("Unsupported runtime.")

    version = requirements.get("contract_version")

    if type(version) is not int or version != CONTRACT_VERSION:
        errors.append("Unsupported runtime contract version.")

    required = requirements.get("capabilities", [])

    if not isinstance(required, list) or not all(
        isinstance(item, str) for item in required
    ):
        errors.append("Invalid capability requirements.")
    else:
        for capability in missing_capabilities(required):
            errors.append(f"Missing capability: {capability}")

    return {
        "compatible": not errors,
        "errors": errors,
    }
