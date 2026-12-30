"""Framework-independent VDL drawing surface."""


class CanvasScene:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.commands = []

    def winfo_width(self):
        return self.width

    def winfo_height(self):
        return self.height

    def delete(self, target):
        if target != "all":
            raise ValueError("Unsupported drawing target.")
        self.commands.clear()

    def create_rectangle(self, *coords, **options):
        return self._record("rectangle", coords, options)

    def create_oval(self, *coords, **options):
        return self._record("oval", coords, options)

    def create_text(self, *coords, **options):
        return self._record("text", coords, options)

    def _record(self, kind, coords, options):
        self.commands.append((kind, coords, options))
        return len(self.commands)
