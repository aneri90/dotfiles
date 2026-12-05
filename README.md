# Dotfiles

Personal dotfiles and machine setup, managed with [domus](https://github.com/zerbiniandrea/domus).
One repo for the Mac (Homebrew) and the Arch WSL box (pacman, AUR via `yay`).

Each folder under `modules/` is one tool: its packages per platform, the config files it
tracks (copies under `files/home/`, mirrored to `~`) and any setup step.

## New machine

```sh
curl -LsSf https://github.com/zerbiniandrea/domus/releases/latest/download/domus-installer.sh | sh
domus init https://github.com/aneri90/dotfiles.git
domus plan      # review
domus apply
```

On a fresh Mac install Homebrew first (https://brew.sh): domus reads `PATH` once, so a
brew installed during `apply` is only seen by the next run.

## Daily use

```sh
domus pull                # git pull + apply: bring in changes from the other machine
domus fetch && domus push # copy live edits (e.g. a Claude skill) into the repo, then push
domus status              # what is out of sync
domus merge               # resolve a file changed on both sides
domus why <file|package>  # which module owns it
```

Files are real copies, not symlinks: an edit in `~` reaches the repo only after
`domus fetch`. Editing the repo copy and running `domus apply` works too.

## Adding a config

```toml
# modules/alacritty/module.toml
description = "alacritty terminal"

[packages]
pacman = ["alacritty"]
cask = ["alacritty"]

[files]
track = ["~/.config/alacritty"]
```

Then `domus fetch ~/.config/alacritty` copies the live files into the module.
`platforms = ["macos"]` limits a module to the Mac; `machines = ["<hostname>"]` to one host.

`~/.shell_secrets` and `~/.zshenv` hold credentials and stay local, untracked.

## Tests

```sh
uvx pytest -q .tests/glflow
```
