# Getting started

Run the entire review pipeline on a synthetic two-second video. This test
uses a temporary directory and does not start systemd or access a camera.

## Prerequisites

Complete the [CPU quickstart](./quickstart.md). From the repository root
with the virtual environment active, check the tools.

```bash
python --version
ffmpeg -version
ffprobe -version
```

Use Python 3.11 or 3.12 and an FFmpeg build with the MPEG-4 encoder.

## First run

Create three sibling directories on a single local filesystem. The following
commands use Bash and GNU sed. Keep the shell open for all steps.

```bash
umask 077
demo=$(mktemp -d)
mkdir -p "$demo"/{private/ready/living,archive/living,transfer}
sed -e "s|^private = .*|private = \"$demo/private\"|" \
    -e "s|^archive = .*|archive = \"$demo/archive\"|" \
    -e "s|^transfer = .*|transfer = \"$demo/transfer\"|" \
    -e 's/^mode = .*/mode = "review"/' config/example.toml > "$demo/demo.toml"
```

Generate one clip, then move it into ready only after FFmpeg exits successfully.

```bash
clip=living_2026-01-31_23-59-59.mkv
ffmpeg -v error -f lavfi -i testsrc2=size=320x180:rate=20 -t 2 -c:v mpeg4 "$demo/test.mkv" &&
    mv "$demo/test.mkv" "$demo/private/ready/living/$clip"
python worker.py run --config "$demo/demo.toml"
```

Wait for the job log to show `"state": "published"`, then press Ctrl+C.
The worker otherwise keeps polling. Check the resulting file and queue.

```bash
ffprobe -v error -show_entries format=duration "$demo/archive/living/2026-01-31/$clip"
python worker.py status --config "$demo/demo.toml"
```

Expect a two-second video, `"queue": 0` and `"failed": 0`. Status reflects
the last heartbeat. It becomes stale after you stop the worker.

## What happened

The worker read the recording date from the filename, sampled eight frames
and published the complete MKV. The example clip has no expected match.
If the destination is missing, check [Troubleshooting](./troubleshooting.md).

## Next steps

[Prepare the service account](./installation.md), [measure capacity](./benchmark.md)
and [roll out one camera](./deployment.md). Keep the archive private during calibration.
