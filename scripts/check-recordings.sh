#!/bin/bash

set -u
CONFIG_FILE="${CONFIG_FILE:-/etc/camera-recorder.conf}"
# shellcheck disable=SC1090
source "$CONFIG_FILE"
ROOT="${RECORDING_ROOT:-/media/recordings}"
MAX_AGE="${MAX_RECORDING_AGE_SECONDS:-120}"

OK=1

for CAMERA in living upstairs basement garage; do
    if [[ " ${MODERATED_CAMERAS:-} " == *" $CAMERA "* ]]; then
        newest=$(stat -c '%Y' "/var/lib/camera-moderation/closed-$CAMERA" 2>/dev/null)
    else
        newest=$(find "$ROOT/$CAMERA" -type f -printf '%T@\n' | sort -nr | head -1)
    fi

    if [ -z "$newest" ]; then
        OK=0
        break
    fi

    age=$(($(date +%s) - ${newest%.*}))

    if [ "$age" -gt "$MAX_AGE" ]; then
        OK=0
        break
    fi
done

if [ "$OK" -eq 1 ]; then
    if [ -n "${HEALTHCHECKS_PING_URL:-}" ]; then
        curl -fsS "$HEALTHCHECKS_PING_URL" >/dev/null
    fi
else
    if [ -n "${HEALTHCHECKS_PING_URL:-}" ]; then
        curl -fsS "${HEALTHCHECKS_PING_URL}/fail" >/dev/null
    fi
fi
