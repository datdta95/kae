"""Initialize local workspace configuration on Debian."""

import ctypes
import errno
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

_AT_FDCWD = -100
_RENAME_NOREPLACE = 1


def _publish_config(staged: Path, destination: Path) -> None:
    """Atomically publish the staged directory without replacing any entry."""
    # Plain rename can replace an empty directory. See rename(2).
    try:
        rename = ctypes.CDLL("libc.so.6", use_errno=True).renameat2
    except (AttributeError, OSError) as exc:
        raise OSError(
            errno.ENOSYS, "Atomic workspace initialization is unavailable", destination
        ) from exc

    rename.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    rename.restype = ctypes.c_int
    if rename(
        _AT_FDCWD,
        os.fsencode(staged),
        _AT_FDCWD,
        os.fsencode(destination),
        _RENAME_NOREPLACE,
    ):
        code = ctypes.get_errno()
        if code in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise OSError(
                code, "Atomic workspace initialization is unavailable", destination
            )
        raise OSError(code, os.strerror(code), destination)


def initialize_workspace(root: Path) -> None:
    """Create both configuration files in an existing workspace directory."""
    root = root.absolute()
    destination = root / "config"
    if destination.exists(follow_symlinks=False):
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), destination)

    with TemporaryDirectory(dir=root, prefix=".kae-config-") as temporary:
        staged = Path(temporary) / "config"
        staged.mkdir()
        files = {"defaults.json": {"log_level": "INFO", "seed": 0}, "engine.json": {}}
        for name, data in files.items():
            (staged / name).write_text(
                json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8"
            )
        _publish_config(staged, destination)
