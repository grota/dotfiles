#!/usr/bin/env bash
# chezmoi re-add pre hook: refresh dumps of state that chezmoi cannot track
# directly, so re-add picks up the latest version.
set -euo pipefail

src="${CHEZMOI_SOURCE_DIR:-${DOTFILESREPO:-$HOME/.local/share/chezmoi}}"

# GNOME: dump dconf settings.
case ":${XDG_CURRENT_DESKTOP:-}:" in
*:GNOME:*) dconf dump / >"$src/chezmoi_ignored/dconf/saved_dconf.dconf" ;;
esac

# Noctalia: export the merged user config without credentials.
if command -v noctalia >/dev/null 2>&1; then
  dest="$src/private_dot_config/noctalia/config.toml"
  tmp="$(mktemp "$dest.XXXXXX")"
  if noctalia config export --credentials omit >"$tmp" 2>/dev/null; then
    mv "$tmp" "$dest"
  else
    rm -f "$tmp"
    echo "re-add hook: noctalia config export failed, config.toml left untouched" >&2
  fi
fi
