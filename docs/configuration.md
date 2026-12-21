# Configuration

## Precedence

`--config` selects one TOML file. The default path is
`/etc/camera-moderation.toml`. The worker reads it at startup. Restart the
service after editing. A camera's `fps` replaces the global value. Its
`thresholds` table overrides individual labels and keeps other global entries.
The worker does not merge environment variables into TOML.

## Settings

The values below come from the example. Supply all required keys, even when
using the example values.

| Key | Example | Effect |
| --- | --- | --- |
| `private` | `/var/lib/camera-moderation` | Local spool, quarantine and SQLite state |
| `archive` | `/media/recordings` | Parent of existing camera directories |
| `transfer` | `/media/.camera-transfer` | Private scratch on the archive filesystem |
| `mode` | `review` | Quarantine matches or opt into `auto-delete` |
| `provider` | `cpu` | Select `cpu` or `cuda` |
| `cpu_fallback` | `false` | Allow a CPU session if CUDA startup fails when true |
| `fps` | 4 | Integer from 1 to 30 |
| `high` | 0.92 | Single-hit threshold, at most 1 |
| `hits` | 2 | Minimum separated hits of one label, integer of at least 2 |
| `gap` | 0.5 | Minimum seconds between counted hits, above 0 and at most 60 |
| `thresholds` | See below | Exact detector labels with scores above 0 and at most `high` |
| `cameras` | `[cameras.living]` | One or more named camera tables |
| `healthchecks` | Omitted | Optional dedicated ping URL. Keep the token private. |

## Example

```toml
--8<-- "config/example.toml"
```

The recorder separately reads `/etc/camera-recorder.conf` for numbered
camera names and RTSP URLs. The monitoring scripts use `MODERATED_CAMERAS`
to select the closure marker. See [One-camera rollout](./deployment.md).

## Decision rules

One worker holds an exclusive SQLite mutex. One warm session processes a
single clip at a time with bounded decoder threads and a 2 GiB service limit.
FFmpeg streams RGB frames scaled proportionally and black-padded on the right
and bottom to 320 square. Use square-pixel camera streams. No frames or
previews are saved. The detector uses maximum confidence per class per frame.
Only labels in thresholds count. Add an exact label from detect.py to opt in.
Camera overrides merge with global thresholds. Example thresholds (0.65–0.75)
are calibration starting points. One score at least 0.92 or two qualifying
samples of the same class at least 0.5 seconds apart flag the clip. Tune high,
hits, gap, fps and thresholds. A hit never shortens the scan.

Missing duration, excessive length (over 180 seconds), decode errors, incomplete
sample count relative to video duration, invalid tensors, changed files and
inference failures block new decisions. The decoder has a 150-second deadline.
Timestamp irregularities can cause conservative failures. A valid short
recording cannot reveal events the camera never sent.

## Review and recovery

```sh
moderate() {
    runuser -u moderator -g camera-readers -G moderator -- /opt/moderation/.venv/bin/python /opt/moderation/worker.py "$@"
}
moderate status
moderate list
moderate failures
journalctl -u camera-moderation -n 50
```

Review quarantined MKVs locally with an authorized private viewer. Stop the
worker to release the mutex for a single mutation. Recorders may continue
staging. Substitute the verified numeric ledger ID and choose one operation.

```sh
systemctl stop camera-moderation
moderate release 42
# Alternative permanent deletion of one reviewed item: moderate delete 42
# After correcting a failed job's cause: moderate retry 42
systemctl start camera-moderation
```

Retries follow after 10 and 20 seconds, then jobs become failed. SQLite
commits the decision and SHA-256 before acting. A no-replace hard link
publishes atomically before the private name is removed. Across filesystems
a private temporary copy is fsynced and SHA-256 verified before linking.
Recovery checks inode ownership of existing links and verifies content
before unlinking. A pending deletion with absent source completes on restart.
Never replace files in place, reuse names, discard the ledger or change roots
while intents are outstanding. Keep private directories writable only by
the trusted service identity. Path checks assume no hostile concurrent
directory replacement by that identity or root.

The optional healthchecks value is a dedicated self-hosted ping URL. Keep
the organizer's HEALTHCHECKS_PING_URL on its existing schedule. Empty pings
run about once a minute including idle time. /fail indicates a failed job,
16 or more pending, oldest age at least 240 seconds or at most 1 GiB free.
Configure missing-ping alerts after three minutes for a stuck process.
Status reports the last ledger snapshot and treats progress older than
180 seconds as stale. Monitor incoming leftovers, quarantine, archive space
and SQLite growth separately. Protect the journal and ledger.

## Calibration and deletion switch

Use consenting adults' private examples on isolated copies outside all shares.
Label whole clips independently including clean controls. Stratify by camera,
daylight, infrared night vision, ordinary shirtless activity, small/distant
subjects, occlusion and short exposures. Separate tuning and held-out days.
Compare published and quarantined clips to ground truth. Count clean clips
flagged divided by all clean clips (false deletion rate), clean clips among
all flags (fraction of proposed deletes wrong), and missed positives divided
by all positive clips. Record errors separately. Repeat per camera and
lighting condition. Zero observed errors on a small sample offers little
assurance. Increase thresholds or separation to reduce false deletes, raise
fps for brief events and benchmark again. At 4 fps events between samples
can be missed. Keep review mode if losses are unacceptable.

Only after evaluating held-out clips and draining pending jobs, set
**`mode = "auto-delete"`** in /etc/camera-moderation.toml and restart
camera-moderation. This applies to subsequently decided jobs including
backlog. Existing quarantines stay untouched. A matching MKV is unlinked
privately. Returning to `mode = "review"` does not cancel committed intents.
Check outstanding actions before restarting after a policy change.
