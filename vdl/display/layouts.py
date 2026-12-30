"""Form-factor layout specifications for VDL virtual devices."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class FormFactorLayout:
    device_type: str
    display_name: str
    aspect_ratio: float
    frame_style: str
    navigation_mode: str
    orientation: str
    frame_width: int
    frame_padding: int
    screen_inset_x: int
    screen_inset_y: int


FORM_FACTOR_LAYOUTS = {
    "phone": FormFactorLayout(
        "phone", "Phone", 9 / 19.5, "phone", "touch", "portrait",
        360, 104, 24, 48
    ),
    "tablet": FormFactorLayout(
        "tablet", "Tablet", 3 / 4, "tablet", "touch", "adaptive",
        440, 56, 20, 20
    ),
    "laptop": FormFactorLayout(
        "laptop", "Laptop", 16 / 10, "laptop", "keyboard_mouse", "landscape",
        560, 100, 20, 20
    ),
    "workstation": FormFactorLayout(
        "workstation", "Workstation", 16 / 9, "desktop", "keyboard_mouse", "landscape",
        600, 80, 20, 20
    ),
    "television": FormFactorLayout(
        "television", "Television", 16 / 9, "television", "remote", "landscape",
        600, 60, 12, 12
    ),
    "console": FormFactorLayout(
        "console", "Console", 16 / 9, "console", "controller", "landscape",
        600, 60, 12, 12
    ),
}


def get_form_factor_layout(device_type: str) -> FormFactorLayout:
    """Return the layout specification for a supported device type."""
    try:
        return FORM_FACTOR_LAYOUTS[device_type]
    except KeyError:
        raise ValueError(
            f"Unsupported device type: {device_type}"
        ) from None


def get_supported_form_factors() -> tuple[str, ...]:
    """Return all supported device types."""
    return tuple(FORM_FACTOR_LAYOUTS)


def get_oriented_form_factor_layout(device_type, orientation="portrait"):
    base = get_form_factor_layout(device_type)

    if device_type not in ("phone", "tablet"):
        return base

    if orientation not in ("portrait", "landscape"):
        raise ValueError("Unsupported orientation.")

    if orientation == "portrait":
        return replace(base, orientation="portrait")

    if device_type == "phone":
        return replace(
            base,
            orientation="landscape",
            aspect_ratio=19.5 / 9,
            frame_width=720,
            frame_padding=48,
            screen_inset_x=24,
            screen_inset_y=12
        )

    return replace(
        base,
        orientation="landscape",
        aspect_ratio=4 / 3,
        frame_width=600
    )
