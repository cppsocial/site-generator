import ctypes
import errno
import os
import select
import struct
import time
from pathlib import Path

_IN_ATTRIB = 0x00000004
_IN_CLOSE_WRITE = 0x00000008
_IN_MOVED_FROM = 0x00000040
_IN_MOVED_TO = 0x00000080
_IN_CREATE = 0x00000100
_IN_DELETE = 0x00000200
_IN_DELETE_SELF = 0x00000400
_IN_MOVE_SELF = 0x00000800
_IN_IGNORED = 0x00008000
_IN_ISDIR = 0x40000000
_WATCH_MASK = (
    _IN_ATTRIB
    | _IN_CLOSE_WRITE
    | _IN_MOVED_FROM
    | _IN_MOVED_TO
    | _IN_CREATE
    | _IN_DELETE
    | _IN_DELETE_SELF
    | _IN_MOVE_SELF
)
_EVENT = struct.Struct("iIII")

_libc = ctypes.CDLL(None, use_errno=True)
_libc.inotify_init1.argtypes = [ctypes.c_int]
_libc.inotify_init1.restype = ctypes.c_int
_libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
_libc.inotify_add_watch.restype = ctypes.c_int


class InotifyWatcher:
    """Recursive Linux inotify watcher for site source trees."""

    def __init__(self, roots: tuple[Path, ...], files: tuple[Path, ...] = ()) -> None:
        self.roots = tuple(root.resolve() for root in roots)
        self.files = frozenset(path.resolve() for path in files)
        self._directories: dict[int, Path] = {}
        self._watched_paths: set[Path] = set()
        self.fd = _libc.inotify_init1(os.O_CLOEXEC)
        if self.fd < 0:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error))
        for root in self.roots:
            if root.is_dir():
                self._add_tree(root)
            elif root.parent.is_dir():
                self._add_directory(root.parent)
        for path in self.files:
            if path.parent.is_dir():
                self._add_directory(path.parent)

    @property
    def directory_count(self) -> int:
        return len(self._watched_paths)

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

    def wait(self, debounce: float = 0.1) -> set[Path]:
        changed = self._read()
        deadline = time.monotonic() + debounce
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return changed
            readable, _, _ = select.select([self.fd], [], [], remaining)
            if not readable:
                return changed
            changed.update(self._read())
            deadline = time.monotonic() + debounce

    def _read(self) -> set[Path]:
        data = os.read(self.fd, 256 * 1024)
        changed: set[Path] = set()
        offset = 0
        while offset < len(data):
            wd, mask, _cookie, length = _EVENT.unpack_from(data, offset)
            offset += _EVENT.size
            name = data[offset : offset + length].split(b"\0", 1)[0]
            offset += length
            directory = self._directories.get(wd)
            if directory is None:
                continue
            path = directory / os.fsdecode(name) if name else directory
            if mask & _IN_IGNORED:
                self._watched_paths.discard(directory)
                self._directories.pop(wd, None)
                continue
            if mask & _IN_ISDIR and mask & (_IN_CREATE | _IN_MOVED_TO):
                if path.is_dir():
                    self._add_tree(path)
            if self._wanted(path):
                changed.add(path)
        return changed

    def _wanted(self, path: Path) -> bool:
        resolved = path.resolve()
        if resolved in self.files:
            return True
        return any(
            resolved == root or resolved.is_relative_to(root) for root in self.roots
        )

    def _add_tree(self, root: Path) -> None:
        self._add_directory(root)
        for directory, names, _files in os.walk(root):
            base = Path(directory)
            for name in names:
                self._add_directory(base / name)

    def _add_directory(self, directory: Path) -> None:
        directory = directory.resolve()
        if directory in self._watched_paths:
            return
        wd = _libc.inotify_add_watch(self.fd, os.fsencode(directory), _WATCH_MASK)
        if wd < 0:
            error = ctypes.get_errno()
            if error in {errno.ENOENT, errno.ENOTDIR}:
                return
            raise OSError(error, os.strerror(error), directory)
        self._directories[wd] = directory
        self._watched_paths.add(directory)
