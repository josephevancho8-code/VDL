"""Native macOS audio backend for VDL."""

from pathlib import Path
import math


class MacAudioService:

    def __init__(self):
        self._player = None
        self.track = None
        self.volume = 50
        self.muted = False
        self.state = "stopped"
        self.error = None

    def load(self, path):
        from AVFoundation import AVAudioPlayer
        from Foundation import NSURL

        path = Path(path).resolve(strict=True)

        if not path.is_file():
            raise ValueError("Invalid audio file.")

        url = NSURL.fileURLWithPath_(str(path))

        player, error = (
            AVAudioPlayer.alloc()
            .initWithContentsOfURL_error_(url, None)
        )

        if player is None:
            raise RuntimeError(
                str(error or "Could not load audio.")
            )

        if not player.prepareToPlay():
            raise RuntimeError("Could not prepare audio.")

        self.stop()
        self._player = player
        self.track = path
        self.error = None
        self._apply_volume()

    def _apply_volume(self):
        if self._player is not None:
            self._player.setVolume_(
                0.0 if self.muted else self.volume / 100
            )

    def play(self):
        if self._player is None:
            raise ValueError("No audio track selected.")

        if not self._player.play():
            self.state = "stopped"
            self.error = "Audio playback failed."
            raise RuntimeError(self.error)

        self.state = "playing"
        self.error = None

    def pause(self):
        if self._player is not None and self.state == "playing":
            self._player.pause()
            self.state = "paused"

    def stop(self):
        if self._player is not None:
            self._player.stop()
            self._player.setCurrentTime_(0.0)

        self.state = "stopped"

    def set_volume(self, volume):
        if type(volume) is not int or not 0 <= volume <= 100:
            raise ValueError("Volume must be between 0 and 100.")

        self.volume = volume
        self._apply_volume()

    def set_muted(self, muted):
        if type(muted) is not bool:
            raise ValueError("Mute state must be boolean.")

        self.muted = muted
        self._apply_volume()

    def seek(self, seconds):
        if self._player is None:
            return False

        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Invalid playback position.")

        self._player.setCurrentTime_(
            min(float(seconds), self._player.duration())
        )

        return True

    def poll(self):
        if (
            self._player is not None
            and self.state == "playing"
            and not self._player.isPlaying()
        ):
            self.stop()

    def information(self):
        self.poll()

        return {
            "track": self.track.name if self.track else None,
            "state": self.state,
            "volume": self.volume,
            "muted": self.muted,
            "position": (
                float(self._player.currentTime())
                if self._player is not None else 0
            ),
            "duration": (
                float(self._player.duration())
                if self._player is not None else 0
            ),
            "error": self.error,
        }
