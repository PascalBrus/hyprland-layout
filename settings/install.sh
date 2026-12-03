#!/bin/sh
# Installs the Settings app for this user, no sudo: settings/README.md#install.
#
#   settings/install.sh                 # install, or re-install over an earlier install
#   settings/install.sh --if-installed  # only if it is installed: hyprpm's build step
#
# Copies the app, the Catalogue and the GIFs to ~/.local/share/threecol-settings,
# the command to ~/.local/bin/threecol-settings and a desktop entry with its
# icon, and stamps the commit (settings/installer.py). Checks the dependencies
# first and installs nothing when one is missing. Never runs a package manager,
# and never touches the plugin or ~/.config/hypr. Needs no tool but python3
# (git only for the stamp). threecol-settings --uninstall removes it.
set -u
case $0 in */*) here=${0%/*} ;; *) here=. ;; esac
here=$(cd "$here" && pwd) || exit 1
data=${XDG_DATA_HOME:-$HOME/.local/share}

if [ "${1-}" = --if-installed ]; then
    [ -f "$data/threecol-settings/installed.json" ] || exit 0
elif [ $# -gt 0 ]; then
    echo "usage: $0 [--if-installed]" >&2
    exit 2
fi

# The dependencies, checked as the app loads them: the same python3, not isolated.
# Each one missing is named; what can't be checked without it is named too.
missing=
need() {
    missing="$missing
  - $1: Arch package $2, or your distro's equivalent${3:+ ($3)}"
}
if ! command -v python3 > /dev/null 2>&1 ||
    ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2> /dev/null; then
    need "Python 3.11 or newer" python
    need "PyGObject" python-gobject "not checked without Python 3.11"
    need "GTK 4" gtk4 "not checked without Python 3.11"
    need "libadwaita" libadwaita "not checked without Python 3.11"
elif ! python3 -c 'import gi' 2> /dev/null; then
    need "PyGObject" python-gobject
    need "GTK 4" gtk4 "not checked without PyGObject"
    need "libadwaita" libadwaita "not checked without PyGObject"
else
    python3 -c 'import gi; gi.require_version("Gtk", "4.0")' 2> /dev/null || need "GTK 4" gtk4
    python3 -c 'import gi; gi.require_version("Adw", "1")' 2> /dev/null || need "libadwaita" libadwaita
fi
if [ -n "$missing" ]; then
    echo "threecol-settings: nothing was installed. The Settings app needs:$missing" >&2
    exit 1
fi

commit=$(git -C "$here" rev-parse HEAD 2> /dev/null) || commit=unknown
python3 -I "$here/installer.py" install "$here" "$commit" || exit 1

case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "threecol-settings: $HOME/.local/bin isn't on your PATH: add it, or start the app from your launcher" >&2 ;;
esac
case $(hyprctl -j plugin list 2> /dev/null) in
    *'"threecol"'*) ;;
    *) echo "threecol-settings: threecol isn't in hyprctl plugin list; the app works, and what you save takes effect once threecol is loaded" >&2 ;;
esac
