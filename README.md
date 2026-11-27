# dotfiles

Config for wezterm and helix, symlinked into place by `bin/install.py`.

## Requirements

- Linux or macOS (Windows is not supported)
- [uv](https://docs.astral.sh/uv/), which provides Python >= 3.13 on first run.
  Without uv, run `python3 bin/install.py` with Python >= 3.11.

## Usage

Run from the repo root, either directly (the shebang calls uv) or via `uv run`:

```sh
uv run bin/install.py --dry-run   # same as: bin/install.py --dry-run
```

```sh
bin/install.py              # create symlinks
bin/install.py --dry-run    # show what would happen, change nothing
bin/install.py --uninstall  # remove symlinks that point into this repo
bin/install.py --yes        # create missing parent dirs without asking
bin/install.py --manifest PATH   # use another manifest
```

- Existing files, dirs or symlinks at a target are **skipped**, never overwritten.
- If a target's parent dir is missing, the script lists all such dirs and asks once
  before creating them. Without `--yes`, non-interactive runs treat this as "no".
- At the end the script prints a report: created / removed / already linked / skipped / failed.
  It exits with 1 if anything failed.

## Manifests

`manifests/linux.toml` and `manifests/macos.toml` are picked automatically by OS.
Each entry maps a path in the repo to a target on the host:

```toml
[links]
".wezterm.lua" = "~/.wezterm.lua"
"helix"        = "~/.config/helix"   # directories are linked as a whole
```

To add a tool, put its config in the repo and add a line to each manifest.

## Note on WSL

Running inside WSL links into the WSL home, not into Windows.
