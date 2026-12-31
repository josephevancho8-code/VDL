"""Portable, responsive rendering of guest-defined interfaces."""

import math
import textwrap

from dataclasses import dataclass

from vdl.display.icons import draw_app_icon


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    def contains(self, x, y):
        return (
            self.x <= x < self.x + self.width
            and self.y <= y < self.y + self.height
        )


def screen_bounds(layout):
    width = layout.frame_width - layout.screen_inset_x * 2

    return Rect(
        layout.screen_inset_x,
        layout.screen_inset_y,
        width,
        width / layout.aspect_ratio
    )


def home_geometry(layout, home, count, page=0):
    screen = screen_bounds(layout)

    key = (
        "columns_landscape"
        if layout.orientation == "landscape"
        else "columns_portrait"
    )

    columns = min(
        home[key],
        max(1, int((screen.width - 24) / 48))
    )

    cell_width = (screen.width - 24) / columns
    icon_size = min(56, cell_width - 12)
    row_height = icon_size + 30

    grid_top = screen.y + 100

    rows = max(
        1,
        int((screen.height - 140) / row_height)
    )

    capacity = columns * rows
    pages = max(1, math.ceil(count / capacity))
    page = max(0, min(page, pages - 1))

    items = []

    for position, index in enumerate(
        range(page * capacity, min(count, (page + 1) * capacity))
    ):
        column = position % columns
        row = position // columns

        tile = Rect(
            screen.x + 12 + column * cell_width,
            grid_top + row * row_height,
            cell_width,
            row_height
        )

        items.append((index, tile))

    pager_y = screen.y + screen.height - 34

    return {
        "screen": screen,
        "items": items,
        "icon_size": icon_size,
        "page": page,
        "pages": pages,
        "previous": Rect(screen.x + 12, pager_y, 76, 25),
        "next": Rect(
            screen.x + screen.width - 88,
            pager_y, 76, 25
        )
    }


def app_geometry(layout, button_count):
    screen = screen_bounds(layout)

    home = Rect(
        screen.x + screen.width * 0.25,
        screen.y + screen.height - 36,
        screen.width * 0.5,
        28
    )

    columns = 2
    rows = math.ceil(button_count / columns)
    start = home.y - 8 - rows * 38

    width = (screen.width - 30) / columns

    buttons = [
        Rect(
            screen.x + 12 + (i % columns) * (width + 6),
            start + (i // columns) * 38,
            width,
            32
        )
        for i in range(button_count)
    ]

    body = Rect(
        screen.x + 16,
        screen.y + 76,
        screen.width - 32,
        max(17, start - screen.y - 84)
    )

    return screen, body, buttons, home


def _paint(canvas, box, rect, color):
    canvas.create_rectangle(
        *box(rect.x, rect.y, rect.width, rect.height),
        fill=color, outline=""
    )


def _text(controller, canvas, box, scale, label,
          x, y, width, color, maximum=15,
          minimum=9, bold=False, anchor="center"):

    label, font = controller._fit_home_title(
        label.replace("\n", " "),
        width * scale,
        scale,
        maximum=maximum,
        minimum=minimum,
        bold=bold
    )

    canvas.create_text(
        *box(x, y, 0, 0)[:2],
        text=label,
        width=width * scale,
        anchor=anchor,
        fill=color,
        font=font
    )


def _button(controller, canvas, box, scale, rect, label, color):
    _paint(canvas, box, rect, color)

    rgb = [
        int(color[i:i + 2], 16)
        for i in (1, 3, 5)
    ]

    foreground = (
        "#17202A"
        if sum(rgb) / 3 > 165
        else "#FFFFFF"
    )

    _text(
        controller, canvas, box, scale,
        label,
        rect.x + rect.width / 2,
        rect.y + rect.height / 2,
        rect.width - 8,
        foreground,
        maximum=13,
        bold=True
    )


def _home_state(controller, apps):
    theme = controller.runtime.guest_ui["home"]

    identity = (
        id(controller.runtime),
        controller.runtime.manifest["version"]
    )

    if getattr(controller, "_guest_ui_identity", None) != identity:
        controller._guest_ui_identity = identity
        controller._guest_ui_page = 0

    geometry = home_geometry(
        controller.form_factor_layout,
        theme,
        len(apps),
        getattr(controller, "_guest_ui_page", 0)
    )

    controller._guest_ui_page = geometry["page"]

    return theme, geometry


def draw_guest_home(controller, canvas, box, scale):
    apps = controller.runtime.get_available_apps()

    theme, geometry = _home_state(controller, apps)

    screen = geometry["screen"]

    _paint(canvas, box, screen, theme["background"])
    controller._draw_status_bar(canvas, box, scale)

    center = screen.x + screen.width / 2

    _text(
        controller, canvas, box, scale,
        theme["title"], center, screen.y + 47,
        screen.width - 24,
        theme["foreground"],
        maximum=26, minimum=12, bold=True
    )

    _text(
        controller, canvas, box, scale,
        theme["subtitle"], center, screen.y + 74,
        screen.width - 24,
        theme["secondary"],
        maximum=14
    )

    size = geometry["icon_size"]

    for index, tile in geometry["items"]:
        app = apps[index]
        icon_x = tile.x + (tile.width - size) / 2

        draw_app_icon(
            canvas, box, app["id"],
            icon_x, tile.y, size
        )

        _text(
            controller, canvas, box, scale,
            app["name"],
            tile.x + tile.width / 2,
            tile.y + size + 12,
            tile.width - 8,
            theme["foreground"],
            maximum=13, minimum=8
        )

    if geometry["pages"] > 1:
        if geometry["page"] > 0:
            _button(
                controller, canvas, box, scale,
                geometry["previous"], "PREV", theme["accent"]
            )

        if geometry["page"] + 1 < geometry["pages"]:
            _button(
                controller, canvas, box, scale,
                geometry["next"], "NEXT", theme["accent"]
            )

        _text(
            controller, canvas, box, scale,
            f'{geometry["page"] + 1}/{geometry["pages"]}',
            center, geometry["previous"].y + 12,
            65, theme["secondary"]
        )


def handle_guest_home_tap(controller, x, y):
    apps = controller.runtime.get_available_apps()
    _, geometry = _home_state(controller, apps)

    if (
        geometry["page"] > 0
        and geometry["previous"].contains(x, y)
    ):
        controller._guest_ui_page -= 1

    elif (
        geometry["page"] + 1 < geometry["pages"]
        and geometry["next"].contains(x, y)
    ):
        controller._guest_ui_page += 1

    else:
        for index, tile in geometry["items"]:
            if tile.contains(x, y):
                controller.runtime.open_app(apps[index]["id"])
                break


def draw_guest_app(controller, canvas, box, scale):
    definition = controller.runtime.guest_ui
    theme = definition["home"]
    app = definition["apps"][controller.runtime.current_app]

    screen, body, buttons, home = app_geometry(
        controller.form_factor_layout,
        len(app["buttons"])
    )

    _paint(canvas, box, screen, theme["background"])
    controller._draw_status_bar(canvas, box, scale)

    _text(
        controller, canvas, box, scale,
        app["title"],
        screen.x + screen.width / 2,
        screen.y + 49,
        screen.width - 24,
        theme["foreground"],
        maximum=23, bold=True
    )

    lines = []

    for paragraph in app["text"].splitlines():
        lines.extend(
            textwrap.wrap(
                paragraph,
                width=max(10, int(body.width / 7))
            ) or [""]
        )

    max_lines = max(1, int(body.height / 17))

    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] += "…"

    for index, line in enumerate(lines):
        _text(
            controller, canvas, box, scale,
            line,
            body.x,
            body.y + index * 17,
            body.width,
            theme["foreground"],
            maximum=13,
            anchor="nw"
        )

    for rect, button in zip(buttons, app["buttons"]):
        _button(
            controller, canvas, box, scale,
            rect, button["label"], theme["accent"]
        )

    _button(
        controller, canvas, box, scale,
        home, "HOME", theme["accent"]
    )


def handle_guest_app_tap(controller, x, y):
    app = controller.runtime.guest_ui["apps"][
        controller.runtime.current_app
    ]

    _, _, buttons, home = app_geometry(
        controller.form_factor_layout,
        len(app["buttons"])
    )

    if home.contains(x, y):
        controller.runtime.go_home()
        return

    for rect, button in zip(buttons, app["buttons"]):
        if rect.contains(x, y):
            if button["action"] == "home":
                controller.runtime.go_home()

            elif button["action"] == "open_app":
                controller.runtime.open_app(button["target"])

            return
