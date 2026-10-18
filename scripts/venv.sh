#!/usr/bin/env bash
# Sourced by the other scripts (not run directly): resolves the version pins
# and the venv's interpreter path in a way that works on linux, macos and
# windows (git-bash / msys). Callers must already be at the repo root.
#
# Windows venvs put the interpreter in .venv/Scripts and name it python.exe;
# everything else uses .venv/bin/python.

# tr guards against a CRLF checkout of the pin files.
BLENDER=$(tr -d '\r' < .blender-version)
PY=$(tr -d '\r' < .python-version)

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) ON_WINDOWS=1 ;;
    *) ON_WINDOWS=0 ;;
esac

# Native tools (python, cargo) want windows paths, not msys /c/... paths.
if [ "$ON_WINDOWS" = 1 ]; then
    REPO=$(cygpath -m "$PWD")
    VENV_PYTHON="$REPO/.venv/Scripts/python.exe"
else
    REPO=$PWD
    VENV_PYTHON="$REPO/.venv/bin/python"
fi

# Print a command that runs the pinned CPython, or fail. The result may
# contain a space ("py -3.13"), so callers expand it unquoted.
find_pinned_python() {
    local cand
    for cand in "python$PY" "py -$PY" python3 python; do
        if $cand -c "import sys; sys.exit('%d.%d' % sys.version_info[:2] != '$PY')" >/dev/null 2>&1; then
            echo "$cand"
            return 0
        fi
    done
    echo "error: python $PY is required (the bpy wheel is built against it)" >&2
    return 1
}
