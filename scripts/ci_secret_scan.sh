#!/usr/bin/env bash
# Keep raw scanner output private and ephemeral, even on failure.
set -euo pipefail
umask 077
: "${GITLEAKS_IMAGE:?Set the pinned Gitleaks image from quality-security.yml}"
mode=${1:-current}
root=$(git rev-parse --show-toplevel)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

scan() {
    local label=$1 mount=$2
    shift 2
    local status=0
    docker run --rm --network none --user "$(id -u):$(id -g)" \
        -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory \
        -e GIT_CONFIG_VALUE_0=/repo \
        -v "$mount:/repo:ro" -w /repo "$GITLEAKS_IMAGE" \
        "$@" --redact=100 --no-banner --ignore-gitleaks-allow \
        --exit-code 23 >"$work/scanner.log" 2>&1 || status=$?
    case $status in
        0) printf '%s: no finding reported.\n' "$label" ;;
        23) printf '::error::%s: potential secret detected. Inspect privately; never print raw findings.\n' "$label" ;;
        *) printf '::error::%s: scan failed (exit %s).\n' "$label" "$status" ;;
    esac
    return "$status"
}

# Pull outside the offline scanner container; no repository credentials passed.
docker pull "$GITLEAKS_IMAGE" >/dev/null
case "$mode" in
    current)
        mkdir "$work/snapshot"
        git -C "$root" archive HEAD | tar -xf - -C "$work/snapshot"
        status=0
        scan 'Tracked snapshot' "$work/snapshot" dir /repo || status=1
        if [[ ${EVENT_NAME:-} == pull_request || ${EVENT_NAME:-} == push ]]; then
            base=${BASE_SHA:-}
            head=${HEAD_SHA:-}
            [[ $head =~ ^[0-9a-f]{40}$ ]] && git -C "$root" cat-file -e "$head^{commit}" || {
                echo '::error::Missing or invalid head commit.'; exit 1;
            }
            if [[ $base == 0000000000000000000000000000000000000000 ]]; then
                # New branch: no previous tip; scan all ancestors of head.
                range=$head
            elif [[ $base =~ ^[0-9a-f]{40}$ ]] && git -C "$root" cat-file -e "$base^{commit}"; then
                range="$base..$head"
            else
                echo '::error::Missing or invalid base commit; history scan cannot be trusted.'
                exit 1
            fi
            scan 'New commits' "$root" git /repo --log-opts="$range" || status=1
        fi
        exit "$status"
        ;;
    history)
        scan 'History of fetched refs' "$root" git /repo --log-opts='--all'
        ;;
    *) echo 'Unknown scan mode.' >&2; exit 2 ;;
esac
