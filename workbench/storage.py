"""Bounded local reads and exclusive publication through pinned parents."""

from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
import secrets
import stat

from . import bootstrap


def read_regular(path: Path, limit: int) -> bytes:
    """Read a single regular file without following links in the path."""
    path = path.absolute()
    with ExitStack() as stack:
        parent = bootstrap._open_root(stack, path.parent)
        name = path if parent is None else path.name
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or info.st_size > limit
        ):
            raise ValueError("Expected a bounded regular file without links.")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(name, flags, dir_fd=parent)
        stack.callback(os.close, fd)
        opened = os.fstat(fd)
        if not os.path.samestat(info, opened) or opened.st_nlink != 1:
            raise ValueError("File changed while opening.")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("File too large.")
        return data


def check_new(path: Path, exists_message: str) -> None:
    """Check a new filename before user interaction. Creation is still exclusive."""
    path = path.absolute()
    with ExitStack() as stack:
        parent = bootstrap._open_root(stack, path.parent)
        name = path if parent is None else path.name
        try:
            os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise FileExistsError(exists_message)


def create_new(path: Path, payload: bytes) -> None:
    """Keep the parent pinned and the final name absent until the write succeeds."""
    path = path.absolute()
    with ExitStack() as stack:
        parent = bootstrap._open_root(stack, path.parent)
        name = path if parent is None else path.name
        staging = f".flow-{secrets.token_hex(16)}.tmp"
        temporary = path.with_name(staging) if parent is None else staging
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(temporary, flags, 0o600, dir_fd=parent)
        try:
            try:
                with os.fdopen(fd, "wb", closefd=False) as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(fd)
            finally:
                os.close(fd)
            if os.name == "nt":
                # Windows rename fails if the destination already exists.
                os.rename(temporary, name)
                temporary = None
            else:
                # POSIX rename can overwrite. Link the finished inode exclusively.
                os.link(
                    temporary, name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False
                )
        finally:
            if temporary is not None:
                os.unlink(temporary, dir_fd=parent)
