#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install this repository's one local skill. No downloads or configuration edits."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys
import tempfile


SKILL_NAME = "japanese-ui-polish"
SOURCE_DIR = Path(__file__).resolve().parent / "skills" / SKILL_NAME
ENGINES = {"codex": ".agents", "claude": ".claude"}


class InstallError(Exception):
    """A condition that can be explained without a traceback."""


def validate_source(source: Path) -> None:
    for entry in (source.parent, source):
        if entry.is_symlink():
            raise InstallError(f"source must not be a symlink: {entry}")
    if not source.is_dir():
        raise InstallError(f"source skill is missing: {source}")
    for entry in source.rglob("*"):
        if entry.is_symlink():
            raise InstallError(f"source contains a symlink: {entry}")
        if not entry.is_dir() and not entry.is_file():
            raise InstallError(f"source contains an unsupported file: {entry}")
    if not (source / "SKILL.md").is_file():
        raise InstallError(f"source is missing SKILL.md: {source}")


def check_destination(base: Path, destination: Path) -> None:
    """Check the selected root's child paths without following their symlinks."""
    current = base
    for part in destination.relative_to(base).parts:
        current = current / part
        if current.is_symlink():
            raise InstallError(f"destination path must not be a symlink: {current}")
        if current.exists() and not current.is_dir():
            raise InstallError(f"destination path is not a directory: {current}")


def same_tree(source: Path, destination: Path) -> bool:
    if not destination.is_dir() or destination.is_symlink():
        return False
    source_entries = {p.relative_to(source): p for p in source.rglob("*")}
    destination_entries = {
        p.relative_to(destination): p for p in destination.rglob("*")
    }
    if source_entries.keys() != destination_entries.keys():
        return False
    for relative, src in source_entries.items():
        dest = destination_entries[relative]
        if dest.is_symlink():
            return False
        if src.is_dir():
            if not dest.is_dir():
                return False
        elif not dest.is_file() or src.read_bytes() != dest.read_bytes():
            return False
    return True


def backup_location(destination: Path) -> Path:
    # Keep old SKILL.md files outside the discovery directory, so an update
    # cannot load both the current and the previous skill.
    backup_root = destination.parent.parent / "skill-backups"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    candidate = backup_root / f"{SKILL_NAME}-{stamp}"
    suffix = 1
    while candidate.exists() or candidate.is_symlink():
        candidate = backup_root / f"{SKILL_NAME}-{stamp}-{suffix}"
        suffix += 1
    return candidate


def install_one(source: Path, destination: Path, backup: Path | None) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Copy first. A failed copy must leave the existing installation intact.
    staging = Path(tempfile.mkdtemp(prefix=".ui-polish-install-", dir=destination.parent))
    payload = staging / SKILL_NAME
    moved_old = False
    try:
        shutil.copytree(source, payload)
        if backup is not None:
            backup.parent.mkdir(parents=True, exist_ok=True)
            destination.rename(backup)
            moved_old = True
        try:
            payload.rename(destination)
        except OSError as install_error:
            if moved_old:
                try:
                    backup.rename(destination)
                except OSError as restore_error:
                    raise InstallError(
                        f"installation failed; your previous skill is still at {backup}. "
                        f"Restoration also failed: {restore_error}"
                    ) from install_error
            raise
    finally:
        shutil.rmtree(staging)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install Japanese UI Polish locally. No network or configuration changes."
    )
    parser.add_argument("engine", choices=("codex", "claude", "both"))
    parser.add_argument(
        "--project",
        type=Path,
        metavar="EXISTING_PATH",
        help="install only for this existing project (default: all projects for this user)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="show what would happen without writing files"
    )
    args = parser.parse_args(argv)

    try:
        source = SOURCE_DIR
        validate_source(source)
        base = args.project.expanduser() if args.project else Path.home()
        if not base.is_dir():
            raise InstallError(f"project/home directory does not exist: {base}")
        base = base.resolve()
        engines = list(ENGINES) if args.engine == "both" else [args.engine]
        plans = []
        # Preflight every requested destination before making the first change.
        for engine in engines:
            destination = base / ENGINES[engine] / "skills" / SKILL_NAME
            check_destination(base, destination)
            unchanged = same_tree(source, destination)
            backup = (
                backup_location(destination)
                if destination.exists() and not unchanged
                else None
            )
            if backup is not None:
                check_destination(base, backup)
            plans.append((destination, unchanged, backup))

        for destination, unchanged, backup in plans:
            if unchanged:
                print(f"Unchanged: {destination}")
            elif args.dry_run:
                print(f"Would {'update' if backup else 'install'}: {destination}")
                if backup is not None:
                    print(f"Would back up: {backup}")
            else:
                install_one(source, destination, backup)
                print(f"Installed: {destination}")
                if backup is not None:
                    print(f"Backup: {backup}")
        return 0
    except (InstallError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Redirected Windows streams can default to a legacy encoding even when
    # paths contain Japanese or emoji. Keep CLI output consistently UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
