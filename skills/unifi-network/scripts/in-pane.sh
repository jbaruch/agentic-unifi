#!/usr/bin/env bash
set -euo pipefail

# secret FILE PROMPT captures one hidden line. run -- CMD [ARGS...] returns CMD's status.
# With no pane backend, print the command for a Bash terminal and exit 3.
# tmux and Terminal exit 124 if the pane hasn't reported after UNIFI_PANE_TIMEOUT seconds (default 900).
usage() {
    printf 'Usage: %s secret FILE PROMPT | run -- CMD [ARGS...]\n' "${0##*/}" >&2
    exit 2
}

capture_secret() (
    set +ax  # no tracing, no allexport: the secret must never reach child environments
    umask 077
    unset secret  # drop any inherited export attribute
    if [[ ! -t 0 ]]; then
        echo "Open a terminal to enter the secret." >&2
        exit 1
    fi
    printf '%s ' "$2" >&2
    if ! IFS= read -rs secret || [[ -z $secret ]]; then
        printf '\nNo secret captured. Retry and enter a nonempty value.\n' >&2
        exit 1
    fi
    printf '\n' >&2
    temp=$(mktemp -- "$1.XXXXXX")
    trap 'rm -f -- "$temp"' EXIT
    printf '%s\n' "$secret" > "$temp"
    mv -f -- "$temp" "$1"
)

remove_status_dir() {
    if ! rm -rf -- "$1"; then
        printf 'Could not remove pane status directory. Remove it manually: %s\n' "$1" >&2
    fi
    return 0
}

main() {
    local payload command_line status_dir status_file backend report status cleanup script
    local timeout=${UNIFI_PANE_TIMEOUT:-900} started
    local -a command_args
    case "${1-}" in
        secret)
            [[ $# == 3 && -n $2 && -n $3 ]] || usage
            if [[ -d $2 || ( $2 == */* && ! -d ${2%/*}/ ) ]]; then
                echo "Choose a secret file path in an existing directory." >&2
                exit 1
            fi
            script=$0
            [[ $script == /* ]] || script=$PWD/$script
            # The pane's Bash receives the helper path, destination and prompt as arguments.
            # shellcheck disable=SC2016
            command_args=(bash -c 'source "$1"; capture_secret "$2" "$3"' bash "$script" "$2" "$3")
            ;;
        run)
            [[ $# -ge 3 && $2 == -- && -n $3 ]] || usage
            command_args=("${@:3}")
            ;;
        *) usage ;;
    esac
    printf -v command_line '%q ' "${command_args[@]}"
    printf -v payload 'cd -- %q && %s' "$PWD" "$command_line"

    if [[ -n ${REX_SESSION-} && -n ${REX_BLOCK-} ]] && command -v rex >/dev/null; then
        exec rex split -b "$REX_BLOCK" --split=below --ratio 25 --wait -- bash -c "$payload"
    elif [[ -n ${TMUX-} ]] && command -v tmux >/dev/null; then
        backend=tmux
    elif command -v osascript >/dev/null && [[ $(uname -s) == Darwin ]]; then
        backend=terminal
    else
        printf 'No pane backend available. Run this in a Bash terminal:\n' >&2
        printf 'bash -c %q\n' "$payload"
        exit 3
    fi

    if [[ ! $timeout =~ ^[0-9]{1,9}$ ]]; then
        echo "Set UNIFI_PANE_TIMEOUT to a whole number of seconds (up to nine digits)." >&2
        return 2
    fi
    status_dir=$(mktemp -d "${TMPDIR:-/tmp}/unifi-pane.XXXXXX")
    status_file=$status_dir/status
    printf -v cleanup 'remove_status_dir %q' "$status_dir"
    # Capture the directory while main's local variables are in scope.
    # shellcheck disable=SC2064
    trap "$cleanup" EXIT
    printf -v report 'printf "%%s\\n" "$?" > %q' "$status_file"
    printf -v payload 'trap %q EXIT; trap "exit 129" HUP; trap "exit 130" INT; trap "exit 143" TERM; %s' "$report" "$payload"
    if [[ $backend == terminal ]]; then
        osascript -e 'on run argv' \
            -e 'tell application "Terminal" to do script ("/bin/bash -c " & quoted form of (item 1 of argv))' \
            -e 'end run' "$payload" >/dev/null
    else
        tmux split-window -v bash -c "$payload"
    fi
    started=$SECONDS
    until [[ -s $status_file ]]; do
        if (( SECONDS - started >= 10#$timeout )); then
            printf 'Pane did not report an exit status within %s seconds. Check the pane before retrying.\n' "$timeout" >&2
            return 124
        fi
        sleep 1
    done
    IFS= read -r status < "$status_file"
    return "$status"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    main "$@"
fi
