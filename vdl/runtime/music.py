"""Virtual device music library."""

from pathlib import Path, PureWindowsPath


class MusicLibrary:

    FORMATS = {
        ".mp3", ".wav", ".ogg", ".flac",
        ".m4a", ".aac", ".opus"
    }

    MAX_IMPORT_BYTES = 64 * 1024 * 1024

    def __init__(self, storage_manager, audio):
        self.storage_manager = storage_manager
        self.audio = audio

    def _filesystem(self):
        if self.storage_manager is None:
            raise RuntimeError("Virtual storage unavailable.")

        return self.storage_manager.filesystems["internal"]

    def _directory(self):
        fs = self._filesystem()
        directory = fs._resolve("Music")

        if not directory.exists():
            fs.create_folder("Music")

        if not directory.is_dir():
            raise ValueError("Invalid music library directory.")

        return directory

    def list_tracks(self):
        directory = self._directory()

        return sorted(
            (
                path.name for path in directory.iterdir()
                if not path.is_symlink()
                and path.is_file()
                and path.suffix.lower() in self.FORMATS
            ),
            key=str.casefold
        )

    def import_track(self, source):
        source = Path(source)

        if not source.is_file():
            raise ValueError("Audio file not found.")

        if source.suffix.lower() not in self.FORMATS:
            raise ValueError("Unsupported audio format.")

        name = source.name

        if (
            name.startswith(".")
            or any(c in name for c in '<>:"/\\\\|?*')
            or any(ord(c) < 32 for c in name)
            or PureWindowsPath(name).is_reserved()
        ):
            raise ValueError("Invalid audio filename.")

        directory = self._directory()

        if any(
            item.name.casefold() == name.casefold()
            for item in directory.iterdir()
        ):
            raise FileExistsError("Track already exists.")

        with source.open("rb") as file:
            content = file.read(self.MAX_IMPORT_BYTES + 1)

        if len(content) > self.MAX_IMPORT_BYTES:
            raise ValueError("Audio file exceeds 64 MB import limit.")

        self._filesystem().write_bytes(
            f"Music/{name}", content
        )

        return name

    def play_track(self, name):
        if name not in self.list_tracks():
            raise ValueError("Track not found in virtual storage.")

        path = self._filesystem()._resolve(f"Music/{name}")

        self.audio.load(path)
        self.audio.play()

    def next_track(self, direction=1):
        tracks = self.list_tracks()

        if not tracks:
            return None

        current = (
            self.audio.track.name if self.audio.track else None
        )

        if current in tracks:
            index = (tracks.index(current) + direction) % len(tracks)
        else:
            index = 0

        self.play_track(tracks[index])
        return tracks[index]
