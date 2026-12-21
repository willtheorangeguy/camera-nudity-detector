#!/bin/bash
set -eu
source /etc/camera-recorder.conf
[[ $1 =~ ^[1-4]$ ]]
name="CAMERA_${1}_NAME"
url="CAMERA_${1}_URL"
exec /opt/moderation/.venv/bin/python /opt/moderation/record.py "${!name}" "${!url}"
