#!/usr/bin/env bash
# Install only simulator dependencies from the runner's signed Ubuntu sources.
set -euo pipefail
if (( $# == 0 )); then
    echo 'Expected simulator package names' >&2
    exit 2
fi
for package in "$@"; do
    case "$package" in
        iverilog|ngspice) ;;
        *) echo "Unexpected simulator package: $package" >&2; exit 2 ;;
    esac
done
source_file=/etc/apt/sources.list.d/ubuntu.sources
[[ -s "$source_file" ]] || { echo "Missing Ubuntu sources: $source_file" >&2; exit 1; }
options=(-o "Dir::Etc::sourcelist=$source_file" -o Dir::Etc::sourceparts=- -o Acquire::Retries=5)
sudo apt-get "${options[@]}" -o APT::Update::Error-Mode=any update
sudo apt-get "${options[@]}" install -y "$@"
