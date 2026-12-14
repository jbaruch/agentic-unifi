#!/usr/bin/env bash
set -euo pipefail

script=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../skills/unifi-network/scripts" && pwd)/in-pane.sh
scratch=$(mktemp -d)
cleanup() {
    if ! rm -rf -- "$scratch"; then
        printf 'Warning: could not remove scratch directory %s. Check permissions and remove it manually.\n' "$scratch" >&2
    fi
    return 0
}
trap cleanup EXIT
unset REX_SESSION TMUX

check() {
    local expected=$1 message=$2 status=0
    shift 2
    output=$(PATH="$scratch" /bin/bash "$script" "$@" 2>&1) || status=$?
    if [[ $status != "$expected" || $output != *"$message"* ]]; then
        printf 'Expected exit %s and %s, got exit %s and %s\n' "$expected" "$message" "$status" "$output" >&2
        exit 1
    fi
}

check 2 Usage
check 2 Usage secret "$scratch/secret"
check 2 Usage secret '' Prompt
check 2 Usage run bash
check 2 Usage run --
check 1 'existing directory' secret "$scratch/missing/secret" Prompt
check 1 'existing directory' secret "$scratch" Prompt
check 3 'No pane backend available.' secret "$scratch/secret file" 'Enter test value'
[[ $output == *'bash -c '* && ! -e "$scratch/secret file" ]]
check 3 'No pane backend available.' run -- /bin/bash -c '[[ $1 == "a b" ]]' bash 'a b'
/bin/bash -c "${output#*$'\n'}"
ln -s /bin/sleep "$scratch/sleep"
ln -s /bin/rm "$scratch/rm"
ln -s /usr/bin/mktemp "$scratch/mktemp"
printf '%s\n' '#!/bin/bash' "[[ \$1 == split-window ]]" > "$scratch/tmux"
chmod +x "$scratch/tmux"
TMUX=mock TMPDIR="$scratch" UNIFI_PANE_TIMEOUT=1 check 124 'Pane did not report' run -- /bin/bash
status_dirs=$(find "$scratch" -name 'unifi-pane.*' -print)
[[ -z $status_dirs ]]
printf 'Passed argument validation, destination checks, both fallback modes, and pane timeout cleanup.\n'
