"""Cross-platform host and virtual-device resource monitoring."""

from dataclasses import dataclass
from pathlib import Path

from vdl.host import HostInterface


@dataclass(frozen=True)
class SystemSnapshot:
    cpu_percent: float | None
    memory_total_mb: int
    memory_used_mb: int
    memory_available_mb: int
    memory_percent: float


class SystemMonitor:
    """Reads host resource information from Linux procfs."""

    def __init__(self, proc_root=None):
        self.proc_root = Path(
            "/proc" if proc_root is None else proc_root
        )

        self._previous_cpu = None

        self._portable_backend = (
            proc_root is None
            and HostInterface.platform() != "linux"
        )

        self._portable_sampled = False

    def _sample_portable(self):
        try:
            import psutil
        except ImportError as error:
            raise RuntimeError(
                "Optional portable resource monitor is unavailable."
            ) from error

        cpu = float(psutil.cpu_percent(interval=None))
        memory = psutil.virtual_memory()

        cpu = max(0.0, min(100.0, cpu))

        if not self._portable_sampled:
            cpu = None

        self._portable_sampled = True

        total = max(0, int(memory.total))
        available = max(
            0, min(total, int(memory.available))
        )

        used = total - available
        mb = 1024 * 1024

        percent = (
            round(used / total * 100.0, 1)
            if total else 0.0
        )

        return SystemSnapshot(
            cpu_percent=cpu,
            memory_total_mb=total // mb,
            memory_used_mb=used // mb,
            memory_available_mb=available // mb,
            memory_percent=percent,
        )

    def _read_cpu_counters(self):
        stat_path = self.proc_root / "stat"

        with stat_path.open("r", encoding="utf-8") as file:
            first_line = file.readline()

        fields = first_line.split()

        if not fields or fields[0] != "cpu":
            raise RuntimeError("Could not read aggregate CPU counters.")

        values = [int(value) for value in fields[1:]]

        if len(values) < 4:
            raise RuntimeError("Incomplete CPU counters.")

        idle = values[3]
        if len(values) > 4:
            idle += values[4]

        return sum(values), idle

    def _read_memory(self):
        meminfo_path = self.proc_root / "meminfo"
        values = {}

        with meminfo_path.open("r", encoding="utf-8") as file:
            for line in file:
                parts = line.split()

                if len(parts) >= 2:
                    key = parts[0].rstrip(":")
                    try:
                        values[key] = int(parts[1])
                    except ValueError:
                        continue

        if "MemTotal" not in values:
            raise RuntimeError("MemTotal is missing from meminfo.")

        total_kb = values["MemTotal"]
        available_kb = values.get(
            "MemAvailable",
            values.get("MemFree", 0),
        )

        used_kb = max(0, total_kb - available_kb)

        return total_kb, used_kb, available_kb

    def sample(self):
        """Return a fresh resource snapshot.

        CPU usage is None on the first sample because a delta is
        required to calculate a meaningful percentage.
        """
        if self._portable_backend:
            return self._sample_portable()

        current_cpu = self._read_cpu_counters()
        cpu_percent = None

        if self._previous_cpu is not None:
            previous_total, previous_idle = self._previous_cpu
            current_total, current_idle = current_cpu

            total_delta = current_total - previous_total
            idle_delta = current_idle - previous_idle

            if total_delta > 0:
                cpu_percent = (
                    100.0 * (total_delta - idle_delta) / total_delta
                )
                cpu_percent = max(0.0, min(100.0, cpu_percent))

        self._previous_cpu = current_cpu

        total_kb, used_kb, available_kb = self._read_memory()

        total_mb = total_kb // 1024
        used_mb = used_kb // 1024
        available_mb = available_kb // 1024

        memory_percent = (
            (used_kb / total_kb) * 100.0 if total_kb else 0.0
        )

        return SystemSnapshot(
            cpu_percent=cpu_percent,
            memory_total_mb=total_mb,
            memory_used_mb=used_mb,
            memory_available_mb=available_mb,
            memory_percent=round(memory_percent, 1),
        )
