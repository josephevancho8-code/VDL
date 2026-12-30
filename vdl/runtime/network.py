"""Virtual network controls for VDL devices."""

from dataclasses import dataclass


@dataclass
class NetworkService:
    wifi_enabled: bool = True
    airplane_mode: bool = False

    def set_wifi(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("Wi-Fi state must be boolean.")

        if enabled and self.airplane_mode:
            raise ValueError("Disable airplane mode first.")

        self.wifi_enabled = enabled

    def set_airplane_mode(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("Airplane mode must be boolean.")

        self.airplane_mode = enabled

        if enabled:
            self.wifi_enabled = False

    def network_allowed(self):
        return self.wifi_enabled and not self.airplane_mode

    def information(self):
        return {
            "wifi_enabled": self.wifi_enabled,
            "airplane_mode": self.airplane_mode,
            "network_allowed": self.network_allowed(),
        }


    def require_connection(self):
        if self.airplane_mode:
            raise ConnectionError("Airplane mode is enabled.")

        if not self.wifi_enabled:
            raise ConnectionError("Virtual Wi-Fi is disabled.")

        return True
