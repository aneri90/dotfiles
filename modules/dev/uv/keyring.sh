#!/usr/bin/env bash
# uv.toml reads private-index credentials through keyring, which needs the Google backend
if uv tool list 2>/dev/null | grep -q '^keyring '; then
  exit 0
fi
# --force: a pip-installed keyring without the Google backend may already own ~/.local/bin/keyring
uv tool install --force keyring --with keyrings.google-artifactregistry-auth
