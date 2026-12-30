"""Platform-aware dependency package selection for VDL."""


def resolve_package(repository, catalog, name, version,
                    platform, architecture):

    matches = []

    for package in catalog:
        if package["name"] != name:
            continue

        if package["version"] != version:
            continue

        if package["platform"] not in (platform, "any"):
            continue

        if package["architecture"] not in (architecture, "any"):
            continue

        score = (
            int(package["platform"] == platform)
            + int(package["architecture"] == architecture)
        )

        matches.append((score, package))

    if not matches:
        raise ValueError(f"No compatible package: {name}")

    best_score = max(score for score, _ in matches)
    best = [p for score, p in matches if score == best_score]

    if len(best) != 1:
        raise ValueError(f"Ambiguous package selection: {name}")

    checksum = best[0]["checksum"]

    if not repository.verify(checksum):
        raise ValueError(f"Missing or corrupted package: {name}")

    return repository.package_path(checksum)
