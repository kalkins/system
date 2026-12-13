# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A personal dotfiles/system configuration repo for synchronizing configs across
machines and setting up new computers. A small Python CLI installs each
package's system dependencies and uses GNU Stow to symlink dotfiles from
`user/packages/<name>/dotfiles*/` into the home directory.

Everything lives under `user/`. The top-level `system/` directory is an empty
leftover.

Arch Linux and macOS are the actively used targets; Ubuntu and Fedora are
supported by the config but untested.

## Running the setup script

Requires [uv](https://docs.astral.sh/uv/) and `stow`. `setup.sh` is a thin
wrapper that `exec`s `uv run python src/main.py`, so dependencies are resolved
from `user/pyproject.toml` automatically.

```bash
# Interactively pick distro, tags and packages, then deploy
user/setup.sh setup

# Deploy using the existing config (the default action)
user/setup.sh
user/setup.sh deploy

# Print the commands that would run without executing them
user/setup.sh deploy --dry-run

# Skip individual steps
user/setup.sh deploy --no-install --no-extra-setup --no-deploy --no-undeploy

# Point at a different config or package dir
user/setup.sh deploy -c ./other-config.yaml -p ./other-packages

# Increase verbosity
user/setup.sh deploy -v        # INFO
user/setup.sh deploy -vv       # DEBUG
```

On a fresh Mac, run `user/bootstrap-macos.sh` instead: it installs `stow` and
`uv` from `user/Brewfile`, then hands off to `setup.sh`. See `README.md` for the full first-run checklist.

The config file is saved to `$XDG_CONFIG_HOME/system-setup/config.yaml`
(defaults to `~/.config/system-setup/config.yaml`). If it does not exist, the
`setup` action runs automatically on first invocation.

## Architecture

### CLI modules (`user/src/`)

| File | Role |
| --- | --- |
| `main.py` | Entry point: set up logging, parse args, load config, run `setup` if the config is missing or requested, then `deploy`. |
| `args.py` | `argparse` wiring; `AppArguments` holds defaults and converts to `AppProperties`. |
| `config.py` | `AppConfig` and its YAML round-trip, the `Distro`/`OS`/`SystemTag` enums, and the default per-distro install commands. |
| `props.py` | `AppProperties`/`AppSteps` — the run-time flags threaded through the actions. |
| `package.py` | `Package.load()` reads a package's `settings.yml` into common / per-tag / per-OS deployment details. |
| `actions/setup.py` | Interactive selection of distro, tags and packages. |
| `actions/deploy.py` | Dependency installation, extra setup, directory creation, and stow/unstow. |
| `utils.py` | Package discovery (`get_packages`) and `run_command` (honours `sudo` and `dry_run`). |

`src/settings.py` is a leftover from an earlier design. Only `ignore` is still
imported; the install/distro tables in it are dead and superseded by
`CommandsConfig` in `config.py`.

### Interactive selection

The pickers in `actions/setup.py` print a numbered list with `[*]` marking the
current selection and accept space-separated expressions: a single index (`3`),
a range (`1-5`), a negated index or range to deselect (`-3`, `-1-5`), `*` for
all, and `-*` for none. An empty line confirms. Packages whose `distros` do not
include the selected distro are not offered.

### Package system

Each directory under `user/packages/` is a package, configured by its
`settings.yml` (or `settings.yaml`). All keys are optional — a package with an
empty settings file just stows `dotfiles/`.

```yaml
distros: [arch, ubuntu, fedora]   # restrict which distros offer this package
enabled_default: true             # pre-selected in the interactive picker
make: true                        # run `make -C <package>` before stowing
submodules: true                  # git submodule update --init --recursive
dotfiles_dir: null                # defaults to "dotfiles"
target_dir: ~                     # stow target, defaults to $HOME
directories:                      # created before stowing, see below
- .local/bin                      # relative to target_dir
- {path: .ssh, mode: "700"}       # mode must be a quoted octal string
dependencies:
  default:
    main: [fzf, zsh]
  macOS:
    main: [gnupg, pinentry-mac]
    cask: [nikitabobko/tap/aerospace]
tags:
  laptop:  {dotfiles_dir: dotfiles-laptop}
  desktop: {dotfiles_dir: dotfiles-desktop}
os:
  linux: {dotfiles_dir: dotfiles-linux}
  macos:
    dotfiles_dir: dotfiles-macos
    directories: [Library/LaunchAgents]
```

Enum names (`distros`, and the keys under `dependencies`, `tags` and `os`) are
parsed case-insensitively, so `macOS` and `macos` are equivalent. An unknown
distro name logs a warning and is ignored; an unknown tag or OS name raises.

The `tags` and `os` blocks take the same fields as the top level, so a variant
can carry its own `dependencies`, `target_dir` and `directories` as well as its
own `dotfiles_dir`. Unlike the top level, a variant's `dotfiles_dir` has no
default: a variant that does not name one stows and unstows nothing, so a block
can add only dependencies or directories.

### Pre-created directories

Stow folds a target directory that does not exist yet into one symlink to the
package directory. Anything a program later writes there (lazygit's
`state.yml`, ssh control sockets, VS Code's caches, `systemctl --user enable`
links) then lands in the repo. `directories` lists the paths to create, with
`mkdir -p` and an optional `chmod`, before the stow of the same block, so stow
links the files inside them one by one. Declare one for any directory a program
writes into, and give the variant block for paths that only exist on one OS.

Paths may use `~`; relative ones are relative to the block's `target_dir`.
`mode` is a quoted string because a bare YAML `700` is decimal and `0700` is
octal 448. If the path or any parent is already a folded symlink into the
packages dir, deploy logs a warning and skips it rather than create the
directory inside the repo: move out whatever does not belong in the repo,
replace the symlink with a real directory, and deploy again.

### Dependency installation

Dependencies are a two-level map: distro → *source* → package list. The source
name selects which install command to use, as configured per distro in
`CommandsConfig.default()`:

| Distro | Sources |
| --- | --- |
| Arch | `main` → `sudo pacman -S --needed`, `aur` → `yay -S --needed` |
| macOS | `main` → `brew install`, `cask` → `brew install --cask` |
| Ubuntu | `main` → `sudo apt-get install` |
| Fedora | `main` → `sudo dnf install` |

`main` is the default source name (`DefaultPackageSource`). A source name that
is not configured for the selected distro is skipped with a warning, so source
keys in a `settings.yml` must match the table above. A `commands:` block in the
config file overrides these defaults; when it is absent (`null`), the built-in
defaults are used.

The `default:` key under `dependencies` applies to every distro; a distro key at
the same level replaces it entirely for that distro rather than merging with it.

### Dotfiles deployment

For each selected package, `deploy` runs in this order: install the common
dependencies, run extra setup (`make`, submodules), create the common
`directories`, stow the common `dotfiles_dir`, then process the tag variants
and the OS variants (dependencies, directories, stow for each).

Stowing is `stow -R -d <package_path> -t <target_dir> <dotfiles_dir>`, so files
in `user/packages/<name>/dotfiles/` are symlinked to their matching path under
`~`. A variant dir that does not exist on disk is skipped.

Variant dirs stack on top of the common one: `dotfiles` is always deployed, plus
`dotfiles-linux`/`dotfiles-macos` for the current OS and
`dotfiles-laptop`/`dotfiles-desktop` for each selected tag.

Deployment is symmetric — anything not selected is actively unstowed with
`stow -D`. That covers deselected packages (common dir and every variant) and
non-matching variants of selected packages, so flipping a tag or moving to
another OS cleans up the old symlinks.

### Config file format

```yaml
distro: Arch
tags: [Laptop]
selected_packages: [git, gnupg, sway, zsh]
commands: null
```

## Conventions used by the dotfiles

Three layering patterns recur, and new configs should follow them:

1. **Numbered drop-in directories.** `.zshrc` sources `~/.zshrc.d/*.zsh` in
   order (`10-env` … `80-functions`), with the OS-specific part (`15-linux`,
   `15-macos`) arriving from a separate stow dir. Sway does the same via
   `include config.d/*/*`, and ssh via `~/.ssh/config.d/`. Prefer adding a new
   numbered fragment over editing an existing one.

2. **`.local` overlays for machine-specific values.** `?*.local` is gitignored
   and the matching `*.local.example` is committed. The pattern requires a
   character before the dot deliberately: a bare `*.local` also matched the
   `.local` *directory*, which silently excluded `dotfiles/.local/bin/`
   scripts from the repo. This is how per-machine
   outputs, keyboard layouts and credentials stay out of the repo. A fresh clone
   therefore contains no `.local` files, and `user/packages/sway/dotfiles-desktop`
   has no committed content at all because every file in it is machine-specific.

3. **Generated configs via `make`.** The `make: true` packages (`i3`,
   `i3blocks`, `offlineimap`) have a Makefile that `cat`s `config.base` and
   `config.local` into `config` and `cp -n`s the example over on first run. The
   generated `config` is gitignored; edit `config.base` instead.

## Gotchas

- There are exactly two submodules: `user/packages/emacs/dotfiles/.emacs.d`
  (Doom Emacs) and `user/packages/zsh/dotfiles/.p10k` (powerlevel10k). Their
  `.gitmodules` names match their paths, so keep the two in sync if either
  package is ever moved.
- `user/packages/*/__pycache__` directories are leftovers from the old
  `settings.py`-based packages and are gitignored.
