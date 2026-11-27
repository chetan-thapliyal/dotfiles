#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# ///
"""Symlink dotfiles into place as listed in ``manifests/<os>.toml``.

Usage: bin/install.py [--dry-run] [--uninstall] [--yes] [--manifest PATH]

Existing targets are never overwritten. Linux and macOS only. Run via uv, which
provides Python >= 3.13; plain ``python3`` >= 3.11 also works.
"""

import argparse
import sys
import tomllib
from collections.abc import Iterable, Sequence
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLATFORMS = {"linux": "linux", "darwin": "macos"}  # sys.platform -> manifest name
STATUS_ORDER = ["created", "removed", "already linked", "skipped", "failed"]

Link = tuple[Path, Path]  # (source in repo, target on host)
Result = tuple[str, Path, str]  # (status, target, detail)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        The parsed arguments.

    Examples:
        >>> parse_args().dry_run  # bin/install.py --dry-run
        True
    """
    p = argparse.ArgumentParser(description="Symlink dotfiles from this repo.")
    p.add_argument(
        "--manifest", type=Path, help="manifest to use instead of the OS default"
    )
    p.add_argument(
        "--dry-run", action="store_true", help="show actions, change nothing"
    )
    p.add_argument(
        "--uninstall",
        action="store_true",
        help="remove symlinks pointing into this repo",
    )
    p.add_argument(
        "--yes",
        action="store_true",
        help="create missing parent dirs without asking",
    )
    return p.parse_args()


def get_platform_name() -> str:
    """Return the manifest name for the current OS.

    Returns:
        ``"linux"`` or ``"macos"``.

    Raises:
        SystemExit: If the OS is not supported.

    Examples:
        >>> get_platform_name()  # on Linux
        'linux'
    """
    name = PLATFORMS.get(sys.platform)
    if name is None:
        sys.exit(f"Unsupported platform: {sys.platform}")
    return name


def load_manifest(path: Path) -> list[Link]:
    """Load the ``[links]`` table of a manifest.

    Args:
        path: Manifest file.

    Returns:
        ``(source, target)`` pairs; sources resolved against the repo, ``~``
        expanded in targets.

    Raises:
        OSError: If the manifest cannot be read.
        tomllib.TOMLDecodeError: If the manifest is not valid TOML.

    Examples:
        >>> load_manifest(REPO / "manifests" / "linux.toml")[0]
        (PosixPath('/repo/.wezterm.lua'), PosixPath('/home/me/.wezterm.lua'))
    """
    with path.open("rb") as f:
        links = tomllib.load(f).get("links", {})
    return [(REPO / src, Path(dst).expanduser()) for src, dst in links.items()]


def is_link_to(dst: Path, src: Path) -> bool:
    """Check whether ``dst`` is a symlink resolving to ``src``.

    Args:
        dst: Path to check.
        src: Expected link destination.

    Returns:
        True if ``dst`` links to ``src``.

    Examples:
        >>> is_link_to(Path("~/.wezterm.lua").expanduser(), REPO / ".wezterm.lua")
        True
    """
    return dst.is_symlink() and dst.resolve() == src.resolve()


def is_occupied(path: Path) -> bool:
    """Check whether anything, including a dangling symlink, exists at ``path``.

    Args:
        path: Path to check.

    Returns:
        True if ``path`` is taken.

    Examples:
        >>> is_occupied(Path.home())
        True
    """
    return path.is_symlink() or path.exists()


def find_missing_parents(links: Iterable[Link]) -> list[Path]:
    """Find parent dirs that must be created for the links still to be made.

    Args:
        links: ``(source, target)`` pairs.

    Returns:
        Sorted missing parent dirs; links with a missing source or an occupied
        target are ignored.

    Examples:
        >>> find_missing_parents([(REPO / "helix", Path("/no/such/helix"))])
        [PosixPath('/no/such')]
    """
    return sorted(
        {
            dst.parent
            for src, dst in links
            if src.exists() and not is_occupied(dst) and not dst.parent.exists()
        }
    )


def confirm_mkdir(dirs: Iterable[Path], *, assume_yes: bool) -> bool:
    """List missing dirs and ask once whether to create them.

    End of input (non-interactive run) counts as "no".

    Args:
        dirs: Missing directories to list.
        assume_yes: Skip the prompt and answer "yes".

    Returns:
        True if the dirs may be created.

    Examples:
        >>> confirm_mkdir([Path("/home/me/.config")], assume_yes=True)
        Missing directories:
          /home/me/.config
        True
    """
    print("Missing directories:")
    for d in dirs:
        print(f"  {d}")
    if assume_yes:
        return True
    try:
        return input("Create them? [y/N] ").strip().lower() == "y"
    except EOFError:
        return False


def create_link(
    src: Path, dst: Path, *, dry_run: bool, may_mkdir: bool
) -> tuple[str, str]:
    """Create the symlink ``dst`` -> ``src`` unless ``dst`` is taken.

    Args:
        src: Source in the repo.
        dst: Symlink to create.
        dry_run: Report the outcome without touching the filesystem.
        may_mkdir: Whether a missing parent dir of ``dst`` may be created.

    Returns:
        ``(status, detail)``; status is ``"created"``, ``"already linked"``,
        ``"skipped"`` or ``"failed"``.

    Examples:
        >>> create_link(REPO / "helix", Path("~/.config/helix").expanduser(),
        ...             dry_run=False, may_mkdir=True)
        ('created', '')
    """
    if not src.exists():
        return "failed", f"source missing: {src}"
    if is_link_to(dst, src):
        return "already linked", ""
    if is_occupied(dst):
        return "skipped", "target exists"
    if not dst.parent.exists() and not may_mkdir:
        return "failed", "parent dir missing"
    if dry_run:
        suffix = "" if dst.parent.exists() else ", creates parent dir"
        return "created", "dry run" + suffix
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.symlink_to(src, target_is_directory=src.is_dir())
    except OSError as e:
        return "failed", e.strerror or str(e)
    return "created", ""


def remove_link(src: Path, dst: Path, *, dry_run: bool) -> tuple[str, str]:
    """Remove ``dst`` only if it is a symlink to ``src``.

    Args:
        src: Source in the repo.
        dst: Symlink to remove.
        dry_run: Report the outcome without touching the filesystem.

    Returns:
        ``(status, detail)``; status is ``"removed"``, ``"skipped"`` or
        ``"failed"``.

    Examples:
        >>> remove_link(REPO / "helix", Path("~/.config/helix").expanduser(),
        ...             dry_run=False)
        ('removed', '')
    """
    if not is_link_to(dst, src):
        return "skipped", "not linked to this repo"
    if dry_run:
        return "removed", "dry run"
    try:
        dst.unlink()
    except OSError as e:
        return "failed", e.strerror or str(e)
    return "removed", ""


def print_report(results: Sequence[Result]) -> None:
    """Print results grouped by status, then a one-line summary.

    Args:
        results: ``(status, target, detail)`` triples.

    Examples:
        >>> print_report([("skipped", Path("/home/me/.wezterm.lua"), "target exists")])
        <BLANKLINE>
          skipped         /home/me/.wezterm.lua  (target exists)
        <BLANKLINE>
        1 skipped
    """
    print()
    for status, dst, detail in sorted(results, key=lambda r: STATUS_ORDER.index(r[0])):
        print(f"  {status:<15} {dst}" + (f"  ({detail})" if detail else ""))
    counts = {s: sum(r[0] == s for r in results) for s in STATUS_ORDER}
    print("\n" + ", ".join(f"{n} {s}" for s, n in counts.items() if n))


def main() -> int:
    """Create or remove the manifest's symlinks and print a report.

    Returns:
        Exit code: 1 if any link failed, else 0.
    """
    args = parse_args()
    manifest = args.manifest or REPO / "manifests" / f"{get_platform_name()}.toml"
    links = load_manifest(manifest)

    may_mkdir = False
    if not args.uninstall:
        dirs = find_missing_parents(links)
        may_mkdir = (
            not dirs or args.dry_run or confirm_mkdir(dirs, assume_yes=args.yes)
        )

    results: list[Result] = []
    for src, dst in links:
        if args.uninstall:
            status, detail = remove_link(src, dst, dry_run=args.dry_run)
        else:
            status, detail = create_link(
                src, dst, dry_run=args.dry_run, may_mkdir=may_mkdir
            )
        results.append((status, dst, detail))

    print_report(results)
    return 1 if any(r[0] == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
