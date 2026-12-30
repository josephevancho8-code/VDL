"""GTK4 rendering adapter for existing VDL screens."""

import math
import gi

gi.require_version("Gtk", "4.0")
gi.require_foreign("cairo")

from gi.repository import Gdk, Pango, PangoCairo


class GTKRenderer:

    @staticmethod
    def color(context, value):
        rgba = Gdk.RGBA()

        if not rgba.parse(value):
            raise ValueError(f"Invalid color: {value}")

        context.set_source_rgba(
            rgba.red, rgba.green, rgba.blue, rgba.alpha
        )

    def render(self, context, scene):
        for kind, coords, options in scene.commands:
            context.save()

            try:
                if kind == "text":
                    self.draw_text(context, coords, options)
                else:
                    self.draw_shape(context, kind, coords, options)
            finally:
                context.restore()

    def draw_shape(self, context, kind, coords, options):
        x1, y1, x2, y2 = coords
        width = x2 - x1
        height = y2 - y1

        if width <= 0 or height <= 0:
            return

        context.new_path()

        if kind == "rectangle":
            context.rectangle(x1, y1, width, height)

        elif kind == "oval":
            context.save()
            context.translate(x1 + width / 2, y1 + height / 2)
            context.scale(width / 2, height / 2)
            context.arc(0, 0, 1, 0, 2 * math.pi)
            context.restore()

        else:
            return

        fill = options.get("fill", "")
        outline = options.get("outline", "black")

        if fill:
            self.color(context, fill)
            context.fill_preserve()

        if outline:
            self.color(context, outline)
            context.set_line_width(options.get("width", 1))
            context.stroke()

        context.new_path()

    def draw_text(self, context, coords, options):
        x, y = coords

        font = options.get("font", ("Arial", 10))
        description = Pango.FontDescription()
        description.set_family(font[0])

        size = font[1]
        pixels = abs(size) if size < 0 else size * 96 / 72

        description.set_absolute_size(
            max(1, pixels) * Pango.SCALE
        )

        if "bold" in font[2:]:
            description.set_weight(Pango.Weight.BOLD)

        layout = PangoCairo.create_layout(context)
        layout.set_font_description(description)
        layout.set_text(str(options.get("text", "")), -1)

        width = options.get("width", 0)

        if width > 0:
            layout.set_width(int(width * Pango.SCALE))
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)

        alignment = {
            "left": Pango.Alignment.LEFT,
            "center": Pango.Alignment.CENTER,
            "right": Pango.Alignment.RIGHT,
        }

        layout.set_alignment(
            alignment.get(
                options.get("justify", "center"),
                Pango.Alignment.CENTER
            )
        )

        _, bounds = layout.get_pixel_extents()
        w = width if width > 0 else bounds.width
        h = bounds.height

        if width <= 0:
            x -= bounds.x

        y -= bounds.y
        anchor = options.get("anchor", "center")

        if anchor in ("n", "center", "s"):
            x -= w / 2
        elif anchor in ("ne", "e", "se"):
            x -= w

        if anchor in ("w", "center", "e"):
            y -= h / 2
        elif anchor in ("sw", "s", "se"):
            y -= h

        self.color(context, options.get("fill", "black"))
        context.move_to(x, y)
        PangoCairo.show_layout(context, layout)
