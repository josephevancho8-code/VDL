"""Portable runtime capability contract for VDL."""

RUNTIME_ID = "vdl"
CONTRACT_VERSION = 1

CAPABILITIES = frozenset({
    "device.profiles",
    "device.lifecycle",
    "storage.virtual",
    "storage.removable",
    "os.lifecycle",
    "apps.registry",
    "apps.installation",
})


def runtime_information():
    return {
        "runtime_id": RUNTIME_ID,
        "contract_version": CONTRACT_VERSION,
        "capabilities": sorted(CAPABILITIES),
    }


def missing_capabilities(required):
    return sorted(set(required) - CAPABILITIES)
