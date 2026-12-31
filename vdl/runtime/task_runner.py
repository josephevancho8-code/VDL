"""Internal development tasks for packaged VDL."""

import sys


def module_command(module):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--vdl-task", module]

    return [sys.executable, "-m", module]


def run_task(arguments):
    if not arguments:
        return 2

    module, *args = arguments

    if module == "compileall":
        import compileall

        previous = sys.argv
        try:
            sys.argv = ["compileall", *args]
            return 0 if compileall.main() else 1
        finally:
            sys.argv = previous

    if module == "unittest":
        import unittest
        import unittest.mock

        program = unittest.main(
            module=None,
            argv=["unittest", *args],
            exit=False
        )

        return 0 if program.result.wasSuccessful() else 1

    print("Unsupported VDL task:", module)
    return 2
