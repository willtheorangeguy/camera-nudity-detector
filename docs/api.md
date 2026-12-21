# CLI reference

Run `python worker.py COMMAND [ID] --config FILE` from the checkout with the
virtual environment active. The worker exposes a CLI and has no HTTP server.
Start with `smoke`. For the installed service use the [moderate shell function](./configuration.md#review-and-recovery).

## Worker arguments

| Argument | Meaning |
| --- | --- |
| `COMMAND` | One of the actions below |
| `ID` | Integer SQLite job ID, required for release, delete and retry |
| `--config FILE` | TOML path, defaults to `/etc/camera-moderation.toml` |
| `-h`, `--help` | Print usage and exit |

## Inspection and processing

| Example | Result |
| --- | --- |
| `python worker.py smoke --config config/example.toml` | Print the verified provider without starting the worker |
| `moderate run` | Poll configured ready directories in the foreground until stopped |
| `moderate status` | Print one JSON object from the ledger and current free space |
| `moderate list` | Print one JSON record per quarantined clip |
| `moderate failures` | Print one JSON record per failed job |

An empty list produces no output. Status reports `queue`, `oldest_s`, `failed`,
`free_bytes`, `provider`, `last_progress` (Unix seconds) and `healthy`.
Read the JSON boolean when monitoring. An unhealthy result can still exit
successfully. The queue counts discovered jobs, including delayed retries.

## Mutations

Stop the worker first. Each action takes the same exclusive mutex as `run`.
Verify the ID, camera and name before acting. Examples use placeholder IDs.

| Example | Required state | Effect |
| --- | --- | --- |
| `moderate release 42` | Quarantined | Publish the reviewed MKV under its recording date |
| `moderate delete 42` | Quarantined | Permanently unlink this MKV without another prompt |
| `moderate retry 18` | Failed | Reset the retry counter and queue the existing job |

Restart the service after the action. Retry preserves a committed action.
Review its `action` field before retrying a job that failed during deletion.

## Other commands

| Command | Arguments |
| --- | --- |
| `python install_model.py nudenet-3.4.2-py3-none-any.whl` | Path to the pinned wheel, run once in a fresh checkout |
| `python benchmark.py config/example.toml test.mkv --rounds 2` | Config and input MKV, then an optional positive round count, default 1 |

See [Benchmarks](./benchmark.md) for how the benchmark simulates camera arrivals.
The optional Healthchecks integration sends empty HTTP GET requests to the
configured URL or its `/fail` suffix. No video or job record goes in the request.
