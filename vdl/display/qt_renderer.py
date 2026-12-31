"""Qt6 rendering adapter for existing VDL display scenes."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPen,
    QTextLayout,
    QTextOption,
)


class QtRenderer:

    @staticmethod
    def color(value):
        color = QColor(value)

        if not color.isValid():
            raise ValueError(f"Invalid color: {value}")

        return color

    def render(self, painter, scene):
        for kind, coords, options in scene.commands:
            painter.save()

            try:
                if kind == "text":
                    self.draw_text(painter, coords, options)
                else:
                    self.draw_shape(painter, kind, coords, options)
            finally:
                painter.restore()

    def draw_shape(self, painter, kind, coords, options):
        x1, y1, x2, y2 = coords

        rect = QRectF(
            x1, y1, x2 - x1, y2 - y1
        )

        if rect.width() <= 0 or rect.height() <= 0:
            return

        fill = options.get("fill", "")
        outline = options.get("outline", "black")

        if fill:
            painter.setBrush(self.color(fill))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)

        if outline:
            pen = QPen(self.color(outline))
            pen.setWidthF(float(options.get("width", 1)))
            painter.setPen(pen)
        else:
            painter.setPen(Qt.PenStyle.NoPen)

        if kind == "rectangle":
            painter.drawRect(rect)
        elif kind == "oval":
            painter.drawEllipse(rect)

    def draw_text(self, painter, coords, options):
        x, y = coords

        description = options.get("font", ("Arial", 10))

        font = QFont(description[0])

        size = description[1]
        pixels = abs(size) if size < 0 else size * 96 / 72

        font.setPixelSize(max(1, round(pixels)))
        font.setBold("bold" in description[2:])

        painter.setFont(font)
        painter.setPen(
            self.color(options.get("fill", "black"))
        )

        text = str(options.get("text", ""))
        width = float(options.get("width", 0) or 0)

        layouts = []
        lines = []
        height = 0.0
        natural_width = 0.0

        for paragraph in text.split("\n"):
            if not paragraph:
                height += QFontMetricsF(font, painter.device()).height()
                continue

            layout = QTextLayout(paragraph, font, painter.device())

            settings = QTextOption()

            settings.setWrapMode(
                QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere
                if width > 0 else QTextOption.WrapMode.NoWrap
            )

            layout.setTextOption(settings)
            layout.beginLayout()

            while True:
                line = layout.createLine()

                if not line.isValid():
                    break

                line.setLineWidth(
                    width if width > 0 else 1000000
                )

                lines.append(
                    (line, height, line.naturalTextWidth())
                )

                natural_width = max(
                    natural_width, line.naturalTextWidth()
                )

                height += line.height()

            layout.endLayout()
            layouts.append(layout)

        actual_width = width if width > 0 else natural_width

        justify = options.get("justify", "center")

        for line, line_y, line_width in lines:
            if justify == "left":
                line_x = 0
            elif justify == "right":
                line_x = actual_width - line_width
            else:
                line_x = (actual_width - line_width) / 2

            line.setPosition(QPointF(line_x, line_y))

        anchor = options.get("anchor", "center")

        if anchor in ("n", "center", "s"):
            x -= actual_width / 2
        elif anchor in ("ne", "e", "se"):
            x -= actual_width

        if anchor in ("w", "center", "e"):
            y -= height / 2
        elif anchor in ("sw", "s", "se"):
            y -= height

        if width > 0:
            painter.setClipRect(
                QRectF(x, y, actual_width, height),
                Qt.ClipOperation.IntersectClip
            )

        ratio = painter.device().devicePixelRatioF()

        x = round(x * ratio) / ratio
        y = round(y * ratio) / ratio

        for layout in layouts:
            layout.draw(painter, QPointF(x, y))
