#!/usr/bin/env bash
set -euo pipefail

script=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../skills/unifi-network/scripts" && pwd)/in-pane.sh
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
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
check 3 'No pane backend available.' secret "$scratch/secret file" 'Enter test value'
[[ $output == *'bash -c '* && ! -e "$scratch/secret file" ]]
check 3 'No pane backend available.' run -- /bin/bash -c '[[ $1 == "a b" ]]' bash 'a b'
/bin/bash -c "${output#*$'\n'}"
printf 'Passed argument validation and both pane fallback modes.\n'
