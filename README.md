# Dotfiles

Personal dotfiles and machine setup, managed with [domus](https://github.com/zerbiniandrea/domus).
One repo for the Mac (Homebrew) and the Arch WSL box (pacman, AUR via `yay`).

Each folder under `modules/` is one tool: its packages per platform, the config files it
tracks (copies under `files/home/`, mirrored to `~`) and any setup step.
Folders between `modules/` and a module only group: `shell/`, `dev/`, `ai/`, `macos/`.

## New machine

```sh
curl -LsSf https://github.com/zerbiniandrea/domus/releases/latest/download/domus-installer.sh | sh
domus init https://github.com/aneri90/dotfiles.git
domus plan      # review
domus apply
```

On a fresh Mac install Homebrew first (https://brew.sh): domus reads `PATH` once, so a
brew installed during `apply` is only seen by the next run.

## Machine still on GNU stow

Its `~` files are symlinks into the old stow folders. Pulling straight to the latest commit
deletes those folders and breaks the links (shell included) before domus can replace them.
Adopt from the commit that has both layouts first:

```sh
cd ~/dotfiles
git status                    # commit and push pending edits first; rebase onto them if needed
git fetch && git checkout 9b7a856   # "feat(domus): ✨ manage dotfiles…": modules + stow folders
curl -LsSf https://github.com/zerbiniandrea/domus/releases/latest/download/domus-installer.sh | sh
domus init ~/dotfiles
domus adopt --dry-run         # review
domus adopt                   # symlinks become real files, synced with modules/
git checkout main && git pull  # drops the stow folders
find ~ -lname '*dotfiles/*' -not -path '*/dotfiles/*'   # should print nothing; on Linux, links of Mac-only modules: delete them
domus plan                    # done when it exits 0; `domus apply` installs anything missing
```

Never run `stow -D` afterwards: it removes links domus did not adopt.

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

## Repos: Ctrl+F / tmux prefix+f

`code-navigator` fuzzy-finds repos: local checkouts first (the ones you open most on top),
then every GitLab and GitHub project you can access that is not cloned yet (☁). Enter on a
☁ entry clones it and drops you in it.

| Remote | Cloned to |
|---|---|
| gitlab.com/`<group>/…/<project>` | `~/gitlab-src/<group>/…/<project>` (what `gpull` and `gclean` scan) |
| github.com/`<owner>/<repo>` | `~/github-src/<owner>/<repo>` (what `gpull` also scans) |

GitLab is scoped to your groups: the first two path levels of the repos you have cloned
(e.g. `maggiolispa/ricerca-sviluppo`, `maggiolispa/devops`). `ctrl-a` toggles to every
GitLab project and back; cloning from a new group adds it to the default view.

Repos in `~/dev` and straight under `~` (like this one) are found too, and their remotes
are not offered again. The project list is cached in `~/.cache/code-navigator/` and
refreshed in the background once a day; `ctrl-r` in the picker refreshes it now (~15 s).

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
uvx pytest -q .tests
```
