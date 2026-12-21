# Architecture

## Overview

The worker controls publication. Only a completed scan or an explicit
review release can place a staged clip in the archive.

```mermaid
flowchart TD
    A[FFmpeg incoming] -->|Confirmed close| B[Ready directory]
    B --> C[Worker and SQLite ledger]
    C --> D[FFmpeg and NudeNet]
    D -->|Scan error| E[Private retry or failure]
    D -->|Clean| F[Dated archive]
    D -->|Match in review| G[Private quarantine]
    D -->|Match in auto-delete| H[Unlink MKV]
    G -->|Release| F
    G -->|Delete| H
```

## Components

### Recorder

`record.py` launches FFmpeg. It verifies the segment list and descriptor
state before renaming the file. Only the recorder hands clips to ready.

### Scanner

`detect.py` validates the pinned model and class order. FFmpeg supplies
sampled RGB frames to one warm session. A hit does not stop decoding.

### Ledger and publisher

`worker.py` discovers clips and records the intended filesystem operation
before executing it. The jobs table uses the camera and filename as a unique
pair. Identity and SHA-256 guard recovery. The pulse table tracks provider
and progress. A separate SQLite mutex serializes operations.

## Directory layout

```text
private/
├── incoming/     recorder-owned open and interrupted files
├── ready/        finalized clips grouped by camera
├── quarantine/   flagged clips awaiting review
├── ledger.db     jobs and worker heartbeat
└── mutex.db      exclusive worker lock
transfer/         verified cross-filesystem copies
archive/          published camera and date directories
```

## Recorder integration

The example /etc/camera-recorder.conf maps instances 1–4 to living, upstairs,
basement and garage via go2rtc on 127.0.0.1 port 8554. `camera-recorder@.service`
runs /usr/local/bin/camera-recorder with the instance number. It uses TCP RTSP,
optional audio, stream copy, Matroska, 60-second clock-aligned segments and reset
timestamps. The existing basename is `living_%Y-%m-%d_%H-%M-%S.mkv` in local time.
The new recorder keeps these options and adds a random suffix for restarts and
DST repeats.

The organizer runs at 00:05 and moves yesterday's loose recordings. It now
skips existing names. The cleanup timer runs at 03:30 plus up to 15 minutes
and uses mtime (+7 days in the example). Keep both on /media/recordings.
The worker publishes directly to
`/media/recordings/living/YYYY-MM-DD/living_YYYY-MM-DD_HH-MM-SS_UUID.mkv`.
Recording time determines the directory. Copies preserve mtime, so delayed
releases may expire at the next cleanup. Legacy and unmoderated clips still
use the organizer. No historical migration required.

Check on the target before deployment:

```sh
systemctl cat camera-recorder@1 camera-recorder-watchdog camera-recording-organizer camera-recording-cleanup
systemctl list-timers 'camera-*'
testparm -s
findmnt -T /media/recordings
timedatectl
```

Supply camera numbers, names, RTSP URLs and RECORDING_ROOT in the existing
root-owned config. Confirm recorder timezone, retention days, SMB reader
accounts, actual share roots, mount devices, backup exclusions and local
Healthchecks URL. Keep credentials out of source control.

## Separate GPU host

The implemented path runs beside the archive. Prefer local CPU if it meets
the target. A separate GPU host requires a transport adapter. Keep recorder
handoff and sole archive/deletion ownership on the LXC. Replace the local
scan call with an authenticated SSH request containing job ID, policy version,
byte count and SHA-256. Stream the closed ready file to private GPU scratch
as .part, fsync, verify and rename before a scan-only process calls detect.scan.
Return the bound ID, hash, policy, model hash, provider, complete sample count,
duration and decision over the authenticated connection. Validate every field
and reject stale, partial or failed replies. Retain the LXC source on timeout.
Acknowledge persisted results and remove only GPU scratch. Exclude scratch
from backups. Never grant the GPU host archive access or run two ledger owners.
No remote adapter is enabled here.
