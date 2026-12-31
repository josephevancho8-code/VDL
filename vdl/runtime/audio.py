"""Shared virtual device audio playback service."""

from pathlib import Path


class AudioService:

    def __init__(self):
        self._gst = None
        self._player = None

        self.track = None
        self.volume = 50
        self.muted = False
        self.state = "stopped"
        self.error = None

    def _initialize(self):
        if self._player is not None:
            return

        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        Gst.init(None)

        player = Gst.ElementFactory.make("playbin")
        video_sink = Gst.ElementFactory.make("fakesink")

        if player is None or video_sink is None:
            raise RuntimeError("Audio backend unavailable.")

        player.set_property("video-sink", video_sink)
        player.set_property("volume", self.volume / 100)
        player.set_property("mute", self.muted)

        self._gst = Gst
        self._player = player

    def load(self, path):
        path = Path(path).resolve(strict=True)

        if not path.is_file():
            raise ValueError("Invalid audio file.")

        self._initialize()
        self.stop()

        self._player.set_property("uri", path.as_uri())

        self.track = path
        self.error = None

    def play(self):
        if self.track is None:
            raise ValueError("No audio track selected.")

        result = self._player.set_state(
            self._gst.State.PLAYING
        )

        if result == self._gst.StateChangeReturn.FAILURE:
            self.stop()
            raise RuntimeError("Audio playback failed.")

        self.state = "playing"
        self.error = None

    def pause(self):
        if self._player is not None and self.state == "playing":
            result = self._player.set_state(
                self._gst.State.PAUSED
            )

            if result == self._gst.StateChangeReturn.FAILURE:
                raise RuntimeError("Could not pause playback.")

            self.state = "paused"

    def stop(self):
        if self._player is not None:
            self._player.set_state(self._gst.State.NULL)

        self.state = "stopped"

    def set_volume(self, volume):
        if type(volume) is not int or not 0 <= volume <= 100:
            raise ValueError("Volume must be between 0 and 100.")

        self.volume = volume

        if self._player is not None:
            self._player.set_property("volume", volume / 100)

    def set_muted(self, muted):
        if type(muted) is not bool:
            raise ValueError("Mute state must be boolean.")

        self.muted = muted

        if self._player is not None:
            self._player.set_property("mute", muted)

    def seek(self, seconds):
        if self._player is None:
            return False

        if seconds < 0:
            raise ValueError("Invalid playback position.")

        return self._player.seek_simple(
            self._gst.Format.TIME,
            self._gst.SeekFlags.FLUSH
            | self._gst.SeekFlags.KEY_UNIT,
            int(seconds * self._gst.SECOND)
        )

    def poll(self):
        if self._player is None:
            return

        gst = self._gst

        message = self._player.get_bus().timed_pop_filtered(
            0, gst.MessageType.ERROR | gst.MessageType.EOS
        )

        if message is None:
            return

        if message.type == gst.MessageType.ERROR:
            error, debug = message.parse_error()
            self.error = str(error)

        self.stop()

    def information(self):
        self.poll()

        position = 0
        duration = 0

        if self._player is not None:
            gst = self._gst

            ok, value = self._player.query_position(
                gst.Format.TIME
            )

            if ok:
                position = max(0, value / gst.SECOND)

            ok, value = self._player.query_duration(
                gst.Format.TIME
            )

            if ok:
                duration = max(0, value / gst.SECOND)

        return {
            "track": self.track.name if self.track else None,
            "state": self.state,
            "volume": self.volume,
            "muted": self.muted,
            "position": position,
            "duration": duration,
            "error": self.error,
        }


# Select the native backend without changing the guest OS API.
import sys

if sys.platform == "darwin":
    from vdl.runtime.mac_audio import MacAudioService as AudioService
