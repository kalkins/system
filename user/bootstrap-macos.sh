#!/bin/sh
set -e

script_abs_path=$(readlink -f "$0")
script_dir=$(dirname "$script_abs_path")

if ! command -v brew >/dev/null; then
    echo "Homebrew is not installed, see https://brew.sh" >&2
    exit 1
fi

brew bundle --file "$script_dir/Brewfile"

# Directories that must exist before stowing are declared per package
# (`directories` in settings.yml) and created by the deploy step
exec sh "$script_dir/setup.sh" "$@"
