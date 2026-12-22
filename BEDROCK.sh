#!/bin/sh
# ---------------------------------------------------------------------------
# BEDROCK - Biologically Effective Dose Research & Open Computation Kit
# Opens the graphical launcher on Linux and macOS.  On macOS, BEDROCK.command
# does the same from a double-click in Finder.
# ---------------------------------------------------------------------------
cd "$(dirname "$0")" || exit 1

# The Python of an active virtual environment, else the one chosen in About
# (kept in ~/.config/bedrock/python), else of a .venv or venv in this folder or
# the one above, else python3 on the PATH; PYTHON overrides them all.
chosen=
chosenFile="${XDG_CONFIG_HOME:-$HOME/.config}/bedrock/python"
[ -r "$chosenFile" ] && IFS= read -r chosen < "$chosenFile"
if [ -z "$PYTHON" ]; then
    for candidate in ${VIRTUAL_ENV:+"$VIRTUAL_ENV/bin/python"} ${chosen:+"$chosen"} ./.venv/bin/python \
                     ./venv/bin/python ../.venv/bin/python ../venv/bin/python; do
        if [ -x "$candidate" ]; then PYTHON="$candidate"; break; fi
    done
fi
[ -n "$PYTHON" ] || PYTHON=$(command -v python3 || command -v python)
# By its full path: Python 3.14 warns at every start about a virtual environment
# reached through '..'.
case "$PYTHON" in */*) PYTHON="$(cd "$(dirname "$PYTHON")" && pwd)/$(basename "$PYTHON")" ;; esac

if [ -z "$PYTHON" ]; then
    echo "BEDROCK: no Python 3 found. Install Python 3.11 or newer: https://www.python.org/downloads/"
    exit 1
fi

if ! "$PYTHON" -c 'import tkinter' >/dev/null 2>&1; then
    echo "BEDROCK: this Python has no tkinter, so the window cannot open."
    echo "  Debian/Ubuntu          : sudo apt install python3-tk"
    echo "  Fedora                 : sudo dnf install python3-tkinter"
    echo "  macOS, Homebrew Python : brew install python-tk"
    echo "  macOS, otherwise       : use the installer from python.org"
    echo
    echo "The calculators themselves do not need tkinter, and can be run"
    echo "from a terminal instead, for example:"
    echo "  $PYTHON core/bedrockSingleShot.py --input cases.xlsx"
    exit 1
fi

exec "$PYTHON" bedrockLauncher.py "$@"
