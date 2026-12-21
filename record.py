"""Linux only. Run as the same user as the worker, with systemd KillMode=control-group."""

import os
import re
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from worker import check, directory, regular, sync


def handoff(proc, folder, ready, cam):
    # The segment muxer can announce a file just before closing its fd.
    for line in proc.stdout:
        name = line.strip()
        check(re.fullmatch(r"[0-9]+\.mkv", name), "unexpected segment list entry")
        src = folder / name
        st = regular(src)
        check(st.st_nlink == 1, "linked incoming file")
        # Require a different open segment or a successful recorder exit.
        deadline = time.monotonic() + 10
        while proc.poll() is None:
            check(time.monotonic() < deadline, "could not verify segment close")
            try:
                targets = {
                    Path(os.readlink(fd))
                    for fd in Path(f"/proc/{proc.pid}/fd").iterdir()
                }
                if src not in targets and any(
                    t.parent == folder and t.suffix == ".mkv" for t in targets
                ):
                    break
            except (FileNotFoundError, PermissionError):
                pass
            time.sleep(0.05)
        if proc.poll() not in (0, None):
            return
        stamp = datetime.fromtimestamp(int(src.stem)).strftime("%Y-%m-%d_%H-%M-%S")
        dest = ready / f"{cam}_{stamp}_{uuid.uuid4().hex}.mkv"
        with src.open("rb") as f:
            os.fsync(f.fileno())
        check(not os.path.lexists(dest), "ready collision")
        os.rename(src, dest)
        (ready.parent.parent / ("closed-" + cam)).touch()
        sync(ready)


def main():
    cam, url = sys.argv[1:]
    check(re.fullmatch("[a-zA-Z0-9_-]+", cam), "invalid camera")
    root = directory(Path("/var/lib/camera-moderation"))
    ready = directory(root / "ready" / cam, True)
    folder = directory(root / "incoming" / cam / uuid.uuid4().hex, True)
    cmd = [
        "/usr/bin/ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "warning",
        "-rtsp_transport",
        "tcp",
        "-i",
        url,
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-c",
        "copy",
        "-f",
        "segment",
        "-segment_time",
        "60",
        "-segment_atclocktime",
        "1",
        "-reset_timestamps",
        "1",
        "-strftime",
        "1",
        "-segment_format",
        "matroska",
        "-segment_list_type",
        "flat",
        "-segment_list",
        "pipe:1",
        str(folder / "%s.mkv"),
    ]
    signal.signal(signal.SIGINT, lambda *_: None)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as proc:
        try:
            handoff(proc, folder, ready, cam)
        except BaseException:
            proc.kill()
            raise
        code = proc.wait()
    if not any(folder.iterdir()):
        folder.rmdir()
    sys.exit(code)


if __name__ == "__main__":
    main()
