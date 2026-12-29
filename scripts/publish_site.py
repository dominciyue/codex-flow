"""Build and check GitHub Pages offline by default. 默认离线构建并检查官网。"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import build_site

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "refs/heads/gh-pages"
FILES = (
    ".nojekyll",
    "cover-en.png",
    "cover-zh.png",
    "demo/index.html",
    "favicon.svg",
    "index.html",
    "robots.txt",
    "schedule.en.html",
    "schedule.zh-CN.html",
    "sitemap.xml",
    "zh/demo/index.html",
    "zh/index.html",
)
DIRECTORIES = {"demo", "zh", "zh/demo"}


def validate(folder):
    """Inspect each entry before descending, including Windows junctions."""
    found = set()

    def visit(path):
        info = path.lstat()
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Links are forbidden in the build. 构建中不允许链接。")
        name = path.relative_to(folder).as_posix()
        if stat.S_ISDIR(info.st_mode) and (path == folder or name in DIRECTORIES):
            for child in path.iterdir():
                visit(child)
        elif stat.S_ISREG(info.st_mode) and name in FILES:
            found.add(name)
        else:
            raise ValueError("Unexpected build entry. 构建中有未获准的文件或目录。")

    visit(folder)
    missing = sorted(set(FILES) - found)
    if missing:
        raise ValueError("Missing files / 缺少文件 " + ", ".join(missing))


def git(cwd, *args, data=None, identity=None):
    env = os.environ.copy()
    # A caller inside a Git hook may have exported its own index and object store.
    for key in (
        "GIT_DIR",
        "GIT_COMMON_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_NAMESPACE",
        "GIT_SHALLOW_FILE",
        "GIT_QUARANTINE_PATH",
    ):
        env.pop(key, None)
    env.update(identity or {})
    result = subprocess.run(
        ["git", "-c", "user.useConfigOnly=true", *args],
        cwd=cwd,
        env=env,
        input=data,
        capture_output=True,
    )
    if result.returncode:
        # Git diagnostics may contain private paths, credentials or remote URLs.
        if args[0] == "var":
            raise ValueError("Missing Git identity. 请配置 Git 提交身份。")
        if args[0] == "fetch":
            raise ValueError("Cannot fetch gh-pages. 请检查远程分支和读取权限。")
        raise ValueError(f"Git {args[0]} failed. Git 操作失败。")
    return result.stdout


def git_identity():
    # Resolve repository-local configuration before switching to the temporary repo.
    identity = {}
    for role in ("AUTHOR", "COMMITTER"):
        prefix = f"GIT_{role}_"
        if os.environ.get(prefix + "NAME") and os.environ.get(prefix + "EMAIL"):
            continue  # commit-tree inherits both values directly.
        ident = git(ROOT, "var", prefix + "IDENT").decode("utf-8")
        name, email = ident.rsplit(" <", 1)
        identity[prefix + "NAME"] = name
        identity[prefix + "EMAIL"] = email.split(">", 1)[0]
    return identity


def check_previous(repo, parent):
    # Inspect the remote tree without checking out even a single remote file.
    entries = git(repo, "ls-tree", "-rzt", parent)
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode = meta.split(b" ", 1)[0]
        name = path.decode("utf-8", errors="replace")
        if mode == b"040000" and name in DIRECTORIES:
            continue
        if mode not in (b"100644", b"100755") or name not in FILES:
            raise ValueError("Unknown gh-pages entry. 拒绝覆盖远程未知文件或链接。")


def push_site(folder, repo, remote):
    if remote is None:
        remote = git(ROOT, "remote", "get-url", "--push", "origin").decode().rstrip("\r\n")
        base = ROOT
    else:
        base = Path.cwd()
    if not remote or remote.startswith("-") or "\n" in remote or "\r" in remote:
        raise ValueError("Invalid remote. 远程地址无效。")
    if (base / remote).is_dir():
        remote = str((base / remote).resolve())

    git(repo, "init", "--bare", "--template=")
    git(repo, "fetch", "--no-tags", "--", remote, BRANCH)
    parent = git(repo, "rev-parse", "--verify", "FETCH_HEAD^{commit}").decode().strip()
    check_previous(repo, parent)
    # Bypass ignore rules, filters and line-ending conversion. Never stage a directory.
    paths = [str(folder / name) for name in FILES]
    blobs = git(repo, "hash-object", "-w", "--no-filters", "--", *paths).splitlines()
    index = b"".join(
        b"100644 " + blob + b"\t" + name.encode() + b"\n"
        for name, blob in zip(FILES, blobs, strict=True)
    )
    git(repo, "update-index", "--index-info", data=index)
    tree = git(repo, "write-tree").decode().strip()
    if tree == git(repo, "rev-parse", parent + "^{tree}").decode().strip():
        print("gh-pages unchanged. 官网内容没有变化。")
        return
    message = "Publish Codex Flow site"
    result = git(
        repo, "commit-tree", tree, "-p", parent, "-m", message, identity=git_identity()
    )
    commit = result.decode().strip()
    git(repo, "push", "--no-follow-tags", "--", remote, f"{commit}:{BRANCH}")
    print("Published gh-pages. 官网已发布。")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--push", action="store_true", help="Push gh-pages / 推送 gh-pages")
    parser.add_argument(
        "--remote",
        help="Trusted URL or bare repository (default: origin push URL) / 可信地址或裸库",
    )
    args = parser.parse_args(argv)
    try:
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "site"
            folder.mkdir()
            try:
                build_site.build(folder)
            except (OSError, KeyError, ValueError) as error:
                raise ValueError("Site build failed. 请检查官网模板和构建输入。") from error
            validate(folder)
            if args.push:
                repo = Path(temp) / "repo"
                repo.mkdir()
                push_site(folder, repo, args.remote)
            else:
                print(f"Dry run / 离线预演 ({len(FILES)} files)\n" + "\n".join(FILES))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError:
        print("Build or Git I/O failed. 请检查构建环境和 Git。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
