# One-camera rollout

record.sh reads the existing numbered config. Linux record.py uses private
per-run incoming directories and epoch-second filenames. It consumes FFmpeg's
flat segment list and verifies the old descriptor has closed and another
segment is open, or the child exited successfully. It fsyncs and atomically
renames to ready. Interrupted files can remain in incoming. Investigate these
manually with that instance stopped. Never admit an unknown partial file
based on age, size or ffprobe. The worker scans ready at startup and about
every five seconds between jobs.

First use a private test archive, its own transfer and private roots, and
`worker.py run --config /path/to/test.toml` in the foreground via the venv.
Create the test archive's living subdirectory. Copy the [synthetic fixture](benchmark.md) to incoming, close it and rename on the same filesystem into
ready/living/living_2026-01-31_23-59-59.mkv. Confirm the date, ledger,
permissions, SMB invisibility and backup exclusions before live rollout.

These are future deployment commands from the repository root as root. Back up
current scripts and config first. Check for conflicting overrides. Keep
`mode = "review"`. Review both Healthchecks consumers if using check-recordings.sh.

```sh
install -m 755 scripts/camera-recorder-watchdog scripts/check-recordings.sh scripts/camera-recording-organizer /usr/local/bin/
install -d /etc/systemd/system/camera-recorder@1.service.d
install -m 644 systemd/recorder.conf /etc/systemd/system/camera-recorder@1.service.d/50-moderation.conf
systemctl daemon-reload
systemctl enable --now camera-moderation.service
systemctl stop camera-recorder-watchdog.timer
# Set MODERATED_CAMERAS="living" in /etc/camera-recorder.conf
systemctl restart camera-recorder@1
journalctl -fu camera-moderation -u camera-recorder@1
```

After the first closure check /var/lib/camera-moderation/closed-living and
restart with `systemctl start camera-recorder-watchdog.timer`. It checks the
closure marker even when every clip is quarantined. Keep MAX_RECORDING_AGE_SECONDS
above the longest keyframe-adjusted interval. Expand by uncommenting camera
tables, restarting the worker and repeating override and marker checks for
instances 2–4. Set `MODERATED_CAMERAS="living upstairs basement garage"` when
all are switched.

## Rollback

Stop affected recorders first to preserve privacy. Inspect pending actions
and preserve private files. Reverting to direct recording bypasses moderation
for future footage. For the single-camera pilot:

```sh
systemctl stop camera-recorder-watchdog.timer camera-recorder@1
systemctl disable --now camera-moderation
mv /etc/systemd/system/camera-recorder@1.service.d/50-moderation.conf /root/50-moderation.conf.disabled
# Remove living from MODERATED_CAMERAS and restore mode = "review".
systemctl daemon-reload
# Only if direct publication is acceptable:
systemctl start camera-recorder@1 camera-recorder-watchdog.timer
```

Leave other moderated cameras and their worker running during partial rollback.
Keep the ledger, incoming, ready and quarantine for private reconciliation.
Never bulk move private directories into the archive.
