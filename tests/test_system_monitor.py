import tempfile
import unittest

from pathlib import Path

from vdl.monitor.system_monitor import SystemMonitor


class SystemMonitorTests(unittest.TestCase):

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.proc = Path(self.temporary_directory.name)
        self.monitor = SystemMonitor(self.proc)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write_cpu(self, values):
        (self.proc / "stat").write_text(
            "cpu " + " ".join(map(str, values)) + "\n",
            encoding="utf-8",
        )

    def write_memory(self, total, available):
        (self.proc / "meminfo").write_text(
            f"MemTotal:       {total} kB\n"
            f"MemAvailable:   {available} kB\n",
            encoding="utf-8",
        )

    def test_reads_memory_information(self):
        self.write_cpu([100, 20, 30, 850, 0])
        self.write_memory(4096000, 1024000)

        snapshot = self.monitor.sample()

        self.assertEqual(snapshot.memory_total_mb, 4000)
        self.assertEqual(snapshot.memory_available_mb, 1000)
        self.assertEqual(snapshot.memory_used_mb, 3000)
        self.assertEqual(snapshot.memory_percent, 75.0)

    def test_first_cpu_sample_is_unavailable(self):
        self.write_cpu([100, 20, 30, 850, 0])
        self.write_memory(4096000, 1024000)

        snapshot = self.monitor.sample()

        self.assertIsNone(snapshot.cpu_percent)

    def test_calculates_cpu_usage(self):
        self.write_cpu([100, 20, 30, 850, 0])
        self.write_memory(4096000, 1024000)
        self.monitor.sample()

        self.write_cpu([150, 30, 50, 870, 0])
        snapshot = self.monitor.sample()

        self.assertEqual(snapshot.cpu_percent, 80.0)

    def test_cpu_usage_stays_within_limits(self):
        self.write_cpu([100, 20, 30, 850, 0])
        self.write_memory(4096000, 1024000)
        self.monitor.sample()

        # Counters advance, but all additional time is idle.
        self.write_cpu([110, 20, 30, 860, 0])
        snapshot = self.monitor.sample()

        self.assertGreaterEqual(snapshot.cpu_percent, 0.0)
        self.assertLessEqual(snapshot.cpu_percent, 100.0)


if __name__ == "__main__":
    unittest.main()
