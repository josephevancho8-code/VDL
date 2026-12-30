"""Virtual networking service tests."""

import unittest

from vdl.runtime.network import NetworkService
from vdl.runtime.engine import OSRuntime


class NetworkServiceTests(unittest.TestCase):

    def test_wifi_control(self):
        network = NetworkService()
        network.set_wifi(False)
        self.assertFalse(network.network_allowed())
        network.set_wifi(True)
        self.assertTrue(network.network_allowed())

    def test_airplane_mode(self):
        network = NetworkService()
        network.set_airplane_mode(True)

        self.assertFalse(network.network_allowed())

        with self.assertRaises(ValueError):
            network.set_wifi(True)

        network.set_airplane_mode(False)
        network.set_wifi(True)
        self.assertTrue(network.network_allowed())

    def test_independent_runtime_networks(self):
        first = OSRuntime("workspace/os")
        second = OSRuntime("workspace/os")

        first.network.set_wifi(False)

        self.assertFalse(first.network.network_allowed())
        self.assertTrue(second.network.network_allowed())
