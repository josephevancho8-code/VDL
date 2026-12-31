"""Responsive text sizing for virtual device displays."""


def fit_single_line(
    text, width, maximum_size, minimum_size, measure
):
    text = " ".join(str(text).split())

    width = max(0, int(width))
    maximum_size = max(1, int(maximum_size))
    minimum_size = max(
        1, min(maximum_size, int(minimum_size))
    )

    for size in range(maximum_size, minimum_size - 1, -1):
        if measure(text, size) <= width:
            return text, size

    ellipsis = "…"

    if measure(ellipsis, minimum_size) > width:
        return "", minimum_size

    low = 0
    high = len(text)

    while low < high:
        middle = (low + high + 1) // 2
        candidate = text[:middle].rstrip() + ellipsis

        if measure(candidate, minimum_size) <= width:
            low = middle
        else:
            high = middle - 1

    return text[:low].rstrip() + ellipsis, minimum_size
