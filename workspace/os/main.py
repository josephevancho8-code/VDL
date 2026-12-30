"""Starting point for the virtual operating system."""


class VirtualOS:
    """Initial virtual OS application structure."""

    def __init__(self):
        self.name = "Virtual OS"
        self.version = "0.1.1"
        self.state = "created"

    def boot(self):
        self.state = "running"
        return f"{self.name} {self.version} is running."

    def shutdown(self):
        self.state = "stopped"
        return f"{self.name} has shut down."


if __name__ == "__main__":
    operating_system = VirtualOS()
    print(operating_system.boot())
