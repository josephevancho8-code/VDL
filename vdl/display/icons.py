"""Portable vector icons for the VDL Virtual OS."""


def draw_app_icon(canvas, box, app_id, x, y, size):
    unit = size / 48

    colors = {
        "settings": "#64748b",
        "files": "#397bdc",
        "browser": "#168eac",
        "music": "#8b5cf6",
    }

    background = colors.get(app_id, "#5267a5")

    def bounds(a, b, w, h):
        return box(
            x + a * unit,
            y + b * unit,
            w * unit,
            h * unit,
        )

    def rect(a, b, w, h, color):
        canvas.create_rectangle(
            *bounds(a, b, w, h),
            fill=color, outline=""
        )

    def oval(a, b, w, h, color, outline=""):
        canvas.create_oval(
            *bounds(a, b, w, h),
            fill=color, outline=outline,
            width=max(1, int(abs(bounds(0, 0, 2, 2)[2]
                                 - bounds(0, 0, 2, 2)[0])))
        )

    # Rounded-square background.
    rect(9, 0, 30, 48, background)
    rect(0, 9, 48, 30, background)

    for a, b in ((0, 0), (30, 0), (0, 30), (30, 30)):
        oval(a, b, 18, 18, background)

    white = "#ffffff"

    if app_id == "settings":
        # Gear.
        for a, b in (
            (21, 7), (21, 35),
            (7, 21), (35, 21),
            (11, 11), (31, 11),
            (11, 31), (31, 31),
        ):
            rect(a, b, 6, 6, white)

        oval(11, 11, 26, 26, white)
        oval(18, 18, 12, 12, background)

    elif app_id == "files":
        # Folder.
        rect(8, 13, 15, 7, "#b9d9ff")
        rect(8, 18, 32, 19, "#b9d9ff")
        rect(10, 22, 30, 15, white)

    elif app_id == "browser":
        # Globe.
        oval(9, 9, 30, 30, "", white)
        oval(17, 9, 14, 30, "", white)
        rect(10, 23, 28, 2, white)
        rect(13, 16, 22, 1, white)
        rect(13, 31, 22, 1, white)

    elif app_id == "music":
        # Musical notes.
        rect(19, 11, 4, 23, white)
        rect(33, 9, 4, 23, white)
        rect(19, 10, 18, 6, white)
        oval(10, 29, 13, 10, white)
        oval(24, 27, 13, 10, white)

    else:
        # Generic icon for user-installed applications.
        for a, b in (
            (12, 12), (26, 12),
            (12, 26), (26, 26)
        ):
            rect(a, b, 10, 10, white)
