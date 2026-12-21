# Troubleshooting

Start with `moderate status`, `moderate failures` and
`journalctl -u camera-moderation -n 50`. Define the
[moderate function](./configuration.md#review-and-recovery) first.
Keep the ledger and source files intact during investigation.

## Startup errors

| Message | Check |
| --- | --- |
| `wrong model hash` or `wrong wheel hash` | Check the pinned wheel and reinstall into a fresh directory using [Installation](./installation.md). |
| `provider unavailable` or `no convolution on requested provider` | Run smoke as the service account. Check the installed runtime, CUDA library paths and device access. |
| `unsafe directory` | Use absolute paths without traversal or symlink components. Check mount availability. |
| `wrong transfer filesystem` | Compare `findmnt -T` on transfer and archive. Use sibling directories on a single mount. |
| `database is locked` | Check for another worker. Stop it before an individual mutation. Keep both database files. |

## Missing clips

| Symptom | Action |
| --- | --- |
| Files stay in incoming | Check the recorder journal and the closure marker. An interrupted segment may lack a verified close. Do not move it into ready based on age. |
| `bad filename` | Compare the camera table and filename with the [recording format](./architecture.md#recorder-integration). |
| `decode error` or `incomplete scan` | Inspect the original privately with ffprobe. Check duration, timestamps and recorder interruptions. Never publish a partial scan. |
| `archive collision` | Inspect both paths privately. The worker refuses to overwrite an unrelated file. Resolve the conflict before a retry. |
| `source changed` or `source replaced` | Stop competing writers and investigate the identity mismatch. Do not substitute another recording under the same job ID. |

## Growing queue

Compare oldest age and free space across multiple status reports. If the
provider is null, check service startup and the last progress timestamp.
If fresh jobs arrive faster than they finish, repeat the [capacity test](./benchmark.md)
on the service host. Inspect failed jobs before [retrying](./api.md#mutations).
A healthy idle worker sends a heartbeat even without new recordings.
