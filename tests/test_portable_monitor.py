"""Portable host resource monitoring tests."""

import sys
import unittest

from types import SimpleNamespace
from unittest.mock import Mock, patch

from vdl.monitor.system_monitor import SystemMonitor


class PortableMonitorTests(unittest.TestCase):

    def test_macos_monitor(self):
        provider = Mock()

        provider.cpu_percent.side_effect = [0.0, 37.5]

        provider.virtual_memory.return_value = SimpleNamespace(
            total=8 * 1024**3,
            available=3 * 1024**3
        )

        with patch(
            "vdl.monitor.system_monitor.HostInterface.platform",
            return_value="macos"
        ), patch.dict(sys.modules, {"psutil": provider}):

            monitor = SystemMonitor()

            first = monitor.sample()
            second = monitor.sample()

        self.assertIsNone(first.cpu_percent)
        self.assertEqual(second.cpu_percent, 37.5)
        self.assertEqual(second.memory_total_mb, 8192)
        self.assertEqual(second.memory_used_mb, 5120)
        self.assertEqual(second.memory_available_mb, 3072)
        self.assertEqual(second.memory_percent, 62.5)

    def test_windows_monitor(self):
        provider = Mock()

        provider.cpu_percent.return_value = 20.0

        provider.virtual_memory.return_value = SimpleNamespace(
            total=4 * 1024**3,
            available=2 * 1024**3
        )

        with patch(
            "vdl.monitor.system_monitor.HostInterface.platform",
            return_value="windows"
        ), patch.dict(sys.modules, {"psutil": provider}):

            monitor = SystemMonitor()
            monitor.sample()
            snapshot = monitor.sample()

        self.assertEqual(snapshot.cpu_percent, 20.0)
        self.assertEqual(snapshot.memory_percent, 50.0)

    def test_optional_dependency_unavailable(self):
        with patch(
            "vdl.monitor.system_monitor.HostInterface.platform",
            return_value="macos"
        ), patch.dict(sys.modules, {"psutil": None}):

            monitor = SystemMonitor()

            with self.assertRaises(RuntimeError):
                monitor.sample()
