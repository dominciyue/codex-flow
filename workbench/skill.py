"""Offline distribution of the same review skill from a checkout or wheel."""

from __future__ import annotations

from contextlib import ExitStack
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import bootstrap, core, storage

TARGETS = {"codex": ".agents", "claude": ".claude", "cursor": ".cursor"}
FILES = ("references/record.md", "agents/openai.yaml", "SKILL.md")
NAME = "codex-flow"


def resources():
    folder = core.BASE / "skills" / NAME
    return {name: (folder / name).read_bytes().replace(b"\r\n", b"\n") for name in FILES}


def archive(path: Path, license_path: Path):
    """A standalone skill with SKILL.md at the archive root, no project files."""
    files = resources()
    files["LICENSE"] = license_path.read_bytes().replace(b"\r\n", b"\n")
    with ZipFile(path, "x") as bundle:
        for name, content in files.items():
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, content, compress_type=ZIP_DEFLATED)


def inspect(folder: Path, files: dict) -> str:
    try:
        with ExitStack() as stack:
            bootstrap._open_root(stack, folder)
    except FileNotFoundError:
        return "missing"
    try:
        if all(
            storage.read_regular(folder / name, len(value) + value.count(b"\n")).replace(
                b"\r\n", b"\n"
            )
            == value
            for name, value in files.items()
        ):
            return "installed"
    except (OSError, ValueError):
        pass
    return "different"


def manage(target: str, project: Path | None, *, install: bool):
    base = (project if project is not None else Path.home()).absolute()
    parent = base / TARGETS[target] / "skills"
    folder = parent / NAME
    files = resources()
    with ExitStack() as stack:
        fd = bootstrap._open_root(stack, base)
        status = inspect(folder, files)
        if install and status == "different":
            raise ValueError(
                f"Existing skill differs. Back it up and move it aside first: {folder}"
            )
        if install and status == "missing":
            for child in (parent.parent, parent):
                fd = bootstrap._directory(stack, child, fd, create=True)
            # Reserve a new directory. Publish the discoverable entry point last.
            os.mkdir(folder if fd is None else NAME, dir_fd=fd)
            fd = bootstrap._directory(stack, folder, fd)
            for name, content in files.items():
                destination = folder / name
                if destination.parent != folder:
                    bootstrap._directory(stack, destination.parent, fd, create=True)
                storage.create_new(destination, content)
            status = inspect(folder, files)
            if status != "installed":
                raise ValueError(f"Skill verification failed. Check {folder}")
    return dict(
        target=target,
        scope="user" if project is None else "project",
        directory=str(folder),
        status=status,
    )
